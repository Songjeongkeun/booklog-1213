import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ApiError, api, errorMessage, type Book } from '../api';
import { useAuth, useLoginId } from '../AuthContext';

function badgeClass(status: string): string {
  if (status === '완독') return 'badge done';
  if (status === '읽는 중') return 'badge reading';
  return 'badge planned';
}

export default function BookListPage() {
  const navigate = useNavigate();
  const auth = useAuth();
  const loginId = useLoginId();
  const [books, setBooks] = useState<Book[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .listBooks()
      .then((res) => {
        if (!cancelled) setBooks(res.items);
      })
      .catch((e) => {
        if (cancelled) return;
        if (e instanceof ApiError && e.status === 401) {
          auth.expire();
          return;
        }
        setBooks([]);
        setError(errorMessage(e));
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function onLogout() {
    setError(null);
    try {
      await auth.logout(); // 성공하면 AuthGuard가 로그인 화면으로 이동시킨다.
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  return (
    <main className="page">
      <div className="topbar">
        <span className="muted" data-testid="login-id">{loginId}</span>
        <div className="actions" style={{ marginTop: 0 }}>
          <button className="primary" onClick={() => navigate('/books/new')}>
            도서 등록
          </button>
          <button onClick={onLogout}>로그아웃</button>
        </div>
      </div>
      <h1>내 도서 목록</h1>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {books !== null && books.length === 0 && !error && (
        <p className="empty">등록된 도서가 없습니다.</p>
      )}
      {books !== null && books.length > 0 && (
        <ul className="book-list">
          {books.map((b) => (
            <li className="book-item" key={b.id}>
              <Link to={`/books/${b.id}`}>
                <span className="book-info">
                  <span className="book-title">{b.title}</span>
                  <br />
                  <span className="book-author">{b.author}</span>
                </span>
                <span className={badgeClass(b.reading_status)}>{b.reading_status}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
