// Mounted read-only into the original storage test tree by check_classroom_s3.py.
import { afterAll, expect, test } from 'vitest';
import { ListObjectsV2Command, S3Client } from '@aws-sdk/client-s3';
import { contentHashOf } from '../src/asset/blob.js';
import { S3AssetByteStore } from '../src/asset/s3-bytes.js';

const endpoint = 'http://127.0.0.1:8333';
const bucket = 'camus-contract';
const accessKeyId = process.env.S3_CONTRACT_ACCESS_KEY;
const secretAccessKey = process.env.S3_CONTRACT_SECRET_KEY;
if (
  process.env.S3_CONTRACT_ENDPOINT !== endpoint ||
  process.env.S3_CONTRACT_BUCKET !== bucket ||
  !accessKeyId || !secretAccessKey
) {
  throw new Error('Use the isolated Classroom storage runner');
}
const options = {
  endpoint, forcePathStyle: true, region: 'us-east-1', maxAttempts: 1,
  credentials: { accessKeyId, secretAccessKey },
};
const client = new S3Client(options);
afterAll(() => client.destroy());

async function material() {
  const blob = new Blob(['Camus study note ' + crypto.randomUUID()]);
  const { contentHash, bytes } = await contentHashOf(blob);
  return { hash: contentHash, data: new Uint8Array(bytes) };
}

test('reopen after a lost write response, retry and isolate identical bytes across workspaces', async () => {
  const { hash, data } = await material();
  const writer = new S3Client(options);
  const retry = new S3AssetByteStore({ client, bucket, prefix: 'first/' });
  const second = new S3AssetByteStore({ client, bucket, prefix: 'second/' });
  const first = new S3AssetByteStore({ client: writer, bucket, prefix: 'first/' });
  // Only the acknowledgement is lost. A real SDK request reached the local object server.
  writer.middlewareStack.add(next => async args => {
    await next(args);
    throw Object.assign(new Error('synthetic acknowledgement lost'), { name: 'TimeoutError' });
  }, { step: 'initialize', name: 'lostAcknowledgement' });
  try {
    await expect(first.write(hash, data)).rejects.toMatchObject({ code: 'ASSET_STORAGE_TIMEOUT' });
    expect(await retry.read(hash)).toEqual(data);
    expect(await second.read(hash)).toBeNull();
    await retry.write(hash, data);
    await second.write(hash, data);
    const list = await client.send(new ListObjectsV2Command({ Bucket: bucket, Prefix: 'first/' }));
    expect(list.Contents?.map(item => item.Key)).toEqual(['first/' + hash]);
    await retry.delete(hash);
    expect(await retry.read(hash)).toBeNull();
    expect(await second.read(hash)).toEqual(data);
  } finally {
    writer.destroy();
    await Promise.all([retry.delete(hash), second.delete(hash)]);
  }
});

test('a cancelled write creates no object and interrupted reads cannot look like deletion', async () => {
  const { hash, data } = await material();
  const store = new S3AssetByteStore({ client, bucket });
  const paused = new S3Client(options);
  let interrupted = true;
  paused.middlewareStack.add(next => async args => {
    if (interrupted) throw Object.assign(new Error('temporary private detail'), { name: 'TimeoutError' });
    return next(args);
  }, { step: 'initialize', name: 'simulateInterruption' });
  const reader = new S3AssetByteStore({ client: paused, bucket });
  try {
    const signal = AbortSignal.abort();
    await expect(store.write(hash, data, { signal })).rejects.toMatchObject({ name: 'AbortError' });
    expect(await store.read(hash)).toBeNull();
    await store.write(hash, data);
    await expect(reader.read(hash)).rejects.toMatchObject({
      code: 'ASSET_STORAGE_UNAVAILABLE', message: '@openmaic/storage: S3 asset byte read failed',
    });
    interrupted = false;
    expect(await reader.read(hash)).toEqual(data);
    const wrongBucket = new S3AssetByteStore({ client, bucket: 'camus-missing-test-bucket' });
    await expect(wrongBucket.read(hash)).rejects.toMatchObject({ code: 'ASSET_STORAGE_UNAVAILABLE' });
    expect(await store.read(hash)).toEqual(data);
  } finally {
    paused.destroy();
    await store.delete(hash);
  }
});

test('a short-lived read link reopens the exact study material from loopback', async () => {
  const { hash, data } = await material();
  const store = new S3AssetByteStore({ client, bucket });
  try {
    await store.write(hash, data);
    const signed = await store.signReadUrl(hash, {
      contentType: 'text/plain', cacheControl: 'private, no-store', expiresInSeconds: 30,
    });
    if (!signed) throw new Error('Local test build lacks the S3 presigner');
    const target = new URL(signed);
    if (target.origin !== endpoint) throw new Error('Test must remain on loopback');
    expect(target.searchParams.get('X-Amz-Expires')).toBe('30');
    const response = await fetch(target, { redirect: 'error' });
    expect(response.status).toBe(200);
    expect(new Uint8Array(await response.arrayBuffer())).toEqual(data);
  } finally {
    await store.delete(hash);
  }
});
