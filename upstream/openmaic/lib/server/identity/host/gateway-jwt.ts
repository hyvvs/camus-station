import { createRemoteJWKSet, errors, jwtVerify } from 'jose';
import type { OwnerAuthMethod } from '@/lib/server/identity';
const { GATEWAY_ISSUER: issuer, GATEWAY_JWKS_URL: keyUrl } = process.env;
if (!issuer || !keyUrl) throw new Error('Gateway owner auth requires issuer and JWKS URL');
const url = new URL(keyUrl);
if (url.protocol !== 'https:' && url.href !== 'http://gateway:8000/gateway/auth/jwks')
  throw new Error('Gateway JWKS must use HTTPS or the private gateway service');
const keys = createRemoteJWKSet(url, { timeoutDuration: 2000 });
// prettier-ignore
const invalidTokenErrors = [errors.JWTExpired, errors.JWTClaimValidationFailed, errors.JWTInvalid, errors.JWSInvalid,
  errors.JWSSignatureVerificationFailed, errors.JWKSNoMatchingKey, errors.JWKSMultipleMatchingKeys, errors.JOSEAlgNotAllowed, errors.JOSENotSupported];
// prettier-ignore
export const gatewayJwtMethod: OwnerAuthMethod = {
  name: 'gatewayJwt',
  async authenticate(req) {
    const authorization = req.headers.get('authorization');
    if (authorization === null) return { status: 'not-applicable' };
    const match = /^Bearer\s+(\S+)$/i.exec(authorization.trim());
    if (!match) return { status: 'invalid' };
    try {
      const { payload } = await jwtVerify(match[1], keys, {
        issuer, audience: 'openmaic', algorithms: ['RS256'], clockTolerance: 5,
      });
      if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/.test(payload.sub ?? '') ||
          !Number.isInteger(payload.exp) || !Number.isInteger(payload.iat) ||
          !Number.isInteger(payload.nbf) || payload.exp! - payload.iat! > 120 ||
          payload.exp! <= payload.iat! || payload.iat! > Math.floor(Date.now() / 1000) + 5)
        return { status: 'invalid' };
      return { status: 'authenticated', principal: {
        ownerId: 'user:' + payload.sub, kind: 'user', roles: new Set(process.env.GATEWAY_INSTALLATION_OWNER_SUBJECT && payload.sub === process.env.GATEWAY_INSTALLATION_OWNER_SUBJECT ? ['course:publish', 'admin'] : ['course:publish']),
        assurance: 'verified', channel: 'gateway',
      } };
    } catch (error) {
      if (invalidTokenErrors.some((kind) => error instanceof kind)) return { status: 'invalid' };
      throw error; // JWKS outage is a server error, never an anonymous fallback.
    }
  },
  describeStoredOwner: (id) => /^user:[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/.test(id) ? { kind: 'user', roles: new Set(process.env.GATEWAY_INSTALLATION_OWNER_SUBJECT && id === 'user:' + process.env.GATEWAY_INSTALLATION_OWNER_SUBJECT ? ['course:publish', 'admin'] : ['course:publish']) } : undefined,
};
