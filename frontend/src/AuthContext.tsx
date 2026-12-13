import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { ApiError, api, setCsrfToken } from './api';

export type AuthState =
  | { status: 'loading' }
  | { status: 'authenticated'; loginId: string }
  // notice=true이면 로그인 화면에서 '로그인해 주세요.'를 표시한다.
  | { status: 'anonymous'; notice: boolean };

interface AuthContextValue {
  state: AuthState;
  login: (loginId: string, password: string) => Promise<void>;
  /** 성공(또는 이미 만료된 세션)이면 anonymous 상태로 전환하고, 그 외 오류는 던진다. */
  logout: () => Promise<void>;
  /** 보호 API가 401을 돌려줬을 때 호출한다. */
  expire: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: 'loading' });

  // 앱 시작·새로고침 시 세션과 CSRF 토큰을 복원한다.
  useEffect(() => {
    let cancelled = false;
    api
      .me()
      .then((info) => {
        if (cancelled) return;
        setCsrfToken(info.csrf_token);
        setState({ status: 'authenticated', loginId: info.login_id });
      })
      .catch(() => {
        if (cancelled) return;
        setCsrfToken(null);
        setState({ status: 'anonymous', notice: true });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (loginId: string, password: string) => {
    const info = await api.login(loginId, password);
    setCsrfToken(info.csrf_token);
    setState({ status: 'authenticated', loginId: info.login_id });
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 401)) throw e;
    }
    setCsrfToken(null);
    setState({ status: 'anonymous', notice: false });
  }, []);

  const expire = useCallback(() => {
    setCsrfToken(null);
    setState({ status: 'anonymous', notice: true });
  }, []);

  const value = useMemo(
    () => ({ state, login, logout, expire }),
    [state, login, logout, expire],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('AuthProvider가 필요합니다.');
  return ctx;
}

export function useLoginId(): string {
  const { state } = useAuth();
  return state.status === 'authenticated' ? state.loginId : '';
}
