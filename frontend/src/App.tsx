import { Navigate, Outlet, Route, Routes } from 'react-router-dom';
import { useAuth } from './AuthContext';
import { MESSAGES } from './api';
import SignupPage from './pages/SignupPage';
import LoginPage from './pages/LoginPage';
import BookListPage from './pages/BookListPage';
import BookFormPage from './pages/BookFormPage';
import BookDetailPage from './pages/BookDetailPage';

/** 보호 화면 접근 제어: 세션이 없으면 '로그인해 주세요.'와 함께 로그인 화면으로 이동한다. */
function AuthGuard() {
  const { state } = useAuth();
  if (state.status === 'loading') {
    return <main className="page"><p className="muted">불러오는 중...</p></main>;
  }
  if (state.status === 'anonymous') {
    return (
      <Navigate
        to="/login"
        replace
        state={state.notice ? { notice: MESSAGES.loginRequired } : undefined}
      />
    );
  }
  return <Outlet />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/signup" element={<SignupPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route element={<AuthGuard />}>
        <Route path="/" element={<BookListPage />} />
        <Route path="/books/new" element={<BookFormPage />} />
        <Route path="/books/:id" element={<BookDetailPage />} />
        <Route path="/books/:id/edit" element={<BookFormPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
