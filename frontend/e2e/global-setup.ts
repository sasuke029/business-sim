import { ADMIN, compose, PASSWORD } from "./helpers";

/** Clear attempt counters (tests sign up many accounts from one address) and make sure the
 * e2e admin exists, made the same way a real admin is: with the command-line tool. */
export default function globalSetup() {
  if (process.env.E2E_NO_DOCKER) return;
  compose(`exec -T redis redis-cli EVAL "for _,k in ipairs(redis.call('keys','bizsim:rl:*')) do redis.call('del',k) end" 0`);
  compose(`exec -T api python -m src.api.manage create-admin --email ${ADMIN.email} --name "${ADMIN.name}" --password-stdin`, `${PASSWORD}\n`);
  // start each run with two-factor off, so the test can go through setting it up
  compose(`exec -T api python -m src.api.manage reset-two-factor --email ${ADMIN.email}`);
}
