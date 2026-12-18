"""Run Classroom's S3 contract against a disposable local object server.

An exact release binary and the recovery test are read-only. The server and SDK share
one network-disabled container. No user endpoints, cloud keys or persistent
storage are passed through. See SETTINGS-ROUTING-02 for the archive digest.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from check_provider_variants import CLASSROOM_IMAGE, ROOT


WEED_DIGEST = "86dbbb843c4eeed7238a3112aa5bc9c2b36f29d717b282b79c2a78db4c440767"
FILES = ["src/asset/s3-bytes.ts", "src/asset/blob.ts", "test/s3-asset-bytes.s3.test.ts",
         "test/setup.ts", "vitest.config.ts"]

CHECK = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {randomBytes, createHash} = require('node:crypto');
const {spawn, spawnSync} = require('node:child_process');
const {setTimeout: delay} = require('node:timers/promises');
const {S3Client, HeadBucketCommand, ListObjectsV2Command} = require('@aws-sdk/client-s3');

async function run(){
  for (const [file, digest] of Object.entries(inputs)) {
    assert.equal(createHash('sha256').update(fs.readFileSync(file)).digest('hex'), digest, file);
  }
  const bucket = 'camus-contract';
  const endpoint = 'http://127.0.0.1:8333';
  const accessKeyId = randomBytes(10).toString('hex');
  const secretAccessKey = randomBytes(24).toString('hex');
  const server = spawn('/opt/weed', [
    'mini','-dir=/tmp/store','-ip=127.0.0.1','-ip.bind=127.0.0.1',
    '-s3.port=8333','-master.volumeSizeLimitMB=8','-volume.max=16',
    '-bucket='+bucket,'-webdav=false','-admin.ui=false'
  ], {cwd:'/tmp', stdio:'ignore', env:{...process.env, AWS_ACCESS_KEY_ID:accessKeyId,
                                      AWS_SECRET_ACCESS_KEY:secretAccessKey}});
  const client = new S3Client({
    endpoint, forcePathStyle:true, region:'us-east-1', maxAttempts:1,
    credentials:{accessKeyId, secretAccessKey}
  });
  try {
    for(let n=0;;n++) {
      if(server.exitCode!==null) throw Error('Object server stopped, exit '+server.exitCode);
      try {
        await client.send(new HeadBucketCommand({Bucket:bucket}),{abortSignal:AbortSignal.timeout(1500)});
        break;
      } catch(error) {
        if (n>=55) throw Error('Object server readiness failed: '+error.name);
        await delay(400);
      }
    }
    const empty = async () => {
      const result = await client.send(new ListObjectsV2Command({Bucket:bucket}));
      assert.equal(result.Contents?.length ?? 0,0,'Unexpected objects in temporary bucket');
    };
    await empty();
    const res = spawnSync(process.execPath, [
      '/app/node_modules/vitest/vitest.mjs','run','--maxWorkers=1','--reporter=json',
      '--testTimeout=30000','test/s3-asset-bytes.s3.test.ts','test/camus-s3-recovery.test.ts'
    ], {encoding:'utf8',timeout:85000,env:{
      ...process.env, STORAGE_S3_CONTRACT_REQUIRED:'1', S3_CONTRACT_ENDPOINT:endpoint,
      S3_CONTRACT_BUCKET:bucket, S3_CONTRACT_ACCESS_KEY:accessKeyId, S3_CONTRACT_SECRET_KEY:secretAccessKey
    }});
    const report = JSON.parse(res.stdout || '{}');
    if(res.status!==0 || !report.success || report.numPassedTests!==6 || report.numTotalTests!==6){
      const failed = report.testResults?.find(s => s.status==='failed');
      const reason = failed?.assertionResults?.find(a => a.status==='failed')?.failureMessages?.[0]
          || failed?.message || res.stderr || 'missing test report';
      console.error(String(reason).replaceAll(accessKeyId,'omitted').replaceAll(secretAccessKey,'omitted').slice(0,350));
      throw Error('Classroom S3 contract failed: '+res.status+' with '+report.numPassedTests+' passes');
    }
    await empty();
    console.log("PASS S3 storage, 3 original contracts, 3 recovery checks and empty bucket after cleanup");
  } finally {
    client.destroy();
    server.kill('SIGTERM');
  }
}
fs.mkdirSync('/tmp/store');
run().then(()=>process.exit(0),err=>{console.error(err.message);process.exit(1)});
"""


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main(binary):
    binary = binary.resolve(strict=True)
    if not binary.is_relative_to((ROOT / ".phase0-artifacts").resolve(strict=True)) or digest(binary) != WEED_DIGEST:
        raise ValueError("Expected the pinned, unmodified Linux SeaweedFS 4.58 binary in private scratch")
    if os.name == "nt" and shutil.disk_usage("C:/").free < 14 * 2**30:
        raise RuntimeError("Reserve C drive space before running Docker")
    storage = Path("packages/@openmaic/storage")
    inputs = {path: digest(ROOT / "upstream/openmaic" / storage / path) for path in FILES}
    recovery = Path(__file__).with_name("classroom_s3_recovery.ts").resolve(strict=True)
    target = "test/camus-s3-recovery.test.ts"
    inputs[target] = digest(recovery)
    inputs["/opt/weed"] = WEED_DIGEST
    subprocess.run([
        "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
        "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--user=1000:1000",
        "--memory=1536m", "--memory-swap=1536m", "--pids-limit=256", "--log-driver=none",
        "--mount", f"type=bind,source={binary},target=/opt/weed,readonly",
        "--mount", f"type=bind,source={recovery},target=/app/{storage.as_posix()}/{target},readonly",
        "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=384m,mode=1777",
        "--tmpfs", "/app/packages/@openmaic/storage/node_modules/.vite:rw,noexec,nosuid,size=32m,mode=1777",
        "--tmpfs", "/app/packages/@openmaic/storage/node_modules/.vite-temp:rw,noexec,nosuid,size=32m,mode=1777",
        "-e", "HOME=/tmp", "-e", "CI=true", "-e", "GOMAXPROCS=2", "-e", "AWS_EC2_METADATA_DISABLED=true",
        "-w", "/app/" + storage.as_posix(), "-i", "--entrypoint", "node", CLASSROOM_IMAGE, "-",
    ], input=("const inputs=" + json.dumps(inputs) + ";\n" + CHECK).encode(), timeout=215, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    main(parser.parse_args().binary)
