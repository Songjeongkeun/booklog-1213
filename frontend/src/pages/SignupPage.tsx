import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { MESSAGES, api, errorMessage } from '../api';

const LOGIN_ID_RE = /^[a-z0-9]{4,20}$/;

function validPassword(pw: string): boolean {
  return pw.length >= 8 && pw.length <= 64 && !/\s/.test(pw);
}

export default function SignupPage() {
  const navigate = useNavigate();
  const [loginId, setLoginId] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    // 클라이언트 검증(서버 검증을 대체하지 않음). 입력값은 변경하지 않는다.
    if (!LOGIN_ID_RE.test(loginId) || !validPassword(password)) {
      setError(MESSAGES.invalid);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.signup(loginId, password);
      navigate('/login'); // 가입 성공만으로 로그인되지 않는다.
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="page">
      <form className="card" onSubmit={onSubmit} noValidate>
        <h1>회원가입</h1>
        <div className="field">
          <label htmlFor="signup-id">아이디</label>
          <input
            id="signup-id"
            type="text"
            autoComplete="username"
            autoCapitalize="none"
            value={loginId}
            onChange={(e) => setLoginId(e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="signup-pw">비밀번호</label>
          <input
            id="signup-pw"
            type="password"
            autoComplete="new-password"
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
            가입
          </button>
        </div>
        <p>
          <Link className="text-link" to="/login">
            로그인으로 이동
          </Link>
        </p>
      </form>
    </main>
  );
}
