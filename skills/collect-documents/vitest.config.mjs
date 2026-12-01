// The test settings file unless the caller set one (run-tests.sh does). Set here, not in package.json's test script:
// npm runs scripts with cmd.exe on Windows, which cannot read `VAR=value command`.
import { fileURLToPath } from 'node:url';

export default {
  test: {
    env: { BUYSIDE_SETTINGS: process.env.BUYSIDE_SETTINGS || fileURLToPath(new URL('../../tests/settings.test.json', import.meta.url)) },
  },
};
