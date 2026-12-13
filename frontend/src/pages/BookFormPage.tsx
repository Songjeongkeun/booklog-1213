import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ApiError, MESSAGES, api, errorMessage, type Book } from '../api';
import { useAuth } from '../AuthContext';

export default function BookFormPage() {
  const { id } = useParams();
  const editing = id !== undefined;
  const navigate = useNavigate();
  const auth = useAuth();

  const [title, setTitle] = useState('');
  const [author, setAuthor] = useState('');
  const [totalPages, setTotalPages] = useState('');
  const [current, setCurrent] = useState<Book | null>(null);
  const [loading, setLoading] = useState(editing);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function handleError(e: unknown) {
    if (e instanceof ApiError && e.status === 401) {
      auth.expire();
      return;
    }
    if (e instanceof ApiError && e.status === 404) {
      setNotFound(true);
      return;
    }
    setError(errorMessage(e));
  }

  // 수정 모드: 기존 값을 불러와 표시한다.
  useEffect(() => {
    if (!editing) return;
    let cancelled = false;
    setLoading(true);
    api
      .getBook(id)
      .then((b) => {
        if (cancelled) return;
        setCurrent(b);
        setTitle(b.title);
        setAuthor(b.author);
        setTotalPages(String(b.total_pages));
      })
      .catch((e) => {
        if (!cancelled) handleError(e);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  function validate(): number | null {
    const t = title.trim();
    const a = author.trim();
    if (t.length < 1 || t.length > 100) return null;
    if (a.length < 1 || a.length > 80) return null;
    if (!/^\d+$/.test(totalPages.trim())) return null;
    const n = Number(totalPages.trim());
    if (n < 1 || n > 10000) return null;
    if (current && n < current.pages_read) return null;
    return n;
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const n = validate();
    if (n === null) {
      setError(MESSAGES.invalid);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const input = { title, author, total_pages: n };
      const saved = editing ? await api.updateBook(id, input) : await api.createBook(input);
      navigate(`/books/${saved.id}`);
    } catch (err) {
      handleError(err);
    } finally {
      setBusy(false);
    }
  }

  async function onLogout() {
    setError(null);
    try {
      await auth.logout();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  function onCancel() {
    navigate(editing ? `/books/${id}` : '/');
  }

  return (
    <main className="page">
      <form className="card" onSubmit={onSubmit} noValidate>
        <h1>{editing ? '도서 수정' : '도서 등록'}</h1>
        {loading && <p className="muted">불러오는 중...</p>}
        {notFound && (
          <p className="error" role="alert">
            {MESSAGES.notFound}
          </p>
        )}
        {!loading && !notFound && (
          <>
            <div className="field">
              <label htmlFor="book-title">제목</label>
              <input
                id="book-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="book-author">저자</label>
              <input
                id="book-author"
                type="text"
                value={author}
                onChange={(e) => setAuthor(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="book-total">전체 페이지 수</label>
              <input
                id="book-total"
                type="number"
                inputMode="numeric"
                step={1}
                value={totalPages}
                onChange={(e) => setTotalPages(e.target.value)}
              />
            </div>
          </>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          {!loading && !notFound && (
            <button type="submit" className="primary" disabled={busy}>
              저장
            </button>
          )}
          <button type="button" onClick={onCancel}>
            취소
          </button>
          <button type="button" onClick={onLogout}>
            로그아웃
          </button>
        </div>
      </form>
    </main>
  );
}
