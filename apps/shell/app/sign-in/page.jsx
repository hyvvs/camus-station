import { Frame } from '../../components/frame.jsx';
import { Login } from '../../components/account.jsx';
import { readConfig } from '../../lib/config.mjs';
export default function SignIn() {
  return <Frame config={readConfig()} active="account">
    <section className="sign-in-card"><p className="eyebrow">YOUR WORKSPACE</p>
      <h1>Welcome back.</h1><p>Sign in to access your learning conversations and tools.</p><Login />
    </section>
  </Frame>;
}
