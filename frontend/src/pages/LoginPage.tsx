import { useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { MESSAGES, errorMessage } from '../api';
import { useAuth } from '../AuthContext';

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const auth = useAuth();
  const notice = (location.state as { notice?: string } | null)?.notice ?? null;
  const [loginId, setLoginId] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    if (!loginId || !password) {
      setError(MESSAGES.loginFailed);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await auth.login(loginId, password);
      navigate('/', { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="page">
      <form className="card" onSubmit={onSubmit} noValidate>
        <h1>로그인</h1>
        {notice && <p className="info">{notice}</p>}
        <div className="field">
          <label htmlFor="login-id">아이디</label>
          <input
            id="login-id"
            type="text"
            autoComplete="username"
            autoCapitalize="none"
            value={loginId}
            onChange={(e) => setLoginId(e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="login-pw">비밀번호</label>
          <input
            id="login-pw"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          <button type="submit" className="primary" disabled={busy}>
            로그인
          </button>
        </div>
        <p>
          <Link className="text-link" to="/signup">
            회원가입으로 이동
          </Link>
        </p>
      </form>
    </main>
  );
}
