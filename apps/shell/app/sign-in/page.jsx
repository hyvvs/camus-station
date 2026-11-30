import { BRAND } from '../../lib/brand.mjs';
import { Frame } from '../../components/frame.jsx';
import { Login } from '../../components/account.jsx';
import { readConfig } from '../../lib/config.mjs';
export default function SignIn() {
  return <Frame config={readConfig()} active="account">
    <Login />
  </Frame>;
}
