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

  // 전체 페이지 수에 적용되는 허용 범위 안내 (수정 시 현재 읽은 페이지 수가 하한)
  const minPages = current ? Math.max(1, current.pages_read) : 1;
  const pagesRangeText = `전체 페이지 수는 ${minPages}쪽 이상 10000쪽 이하의 정수로 입력해 주세요.`;
  const pagesBelowReadText = current
    ? `현재 ${current.pages_read}쪽을 읽었으므로 전체 페이지 수는 ${minPages}쪽 이상이어야 합니다.`
    : '';

  function handleError(e: unknown) {
    if (e instanceof ApiError && e.status === 401) {
      auth.expire();
      return;
    }
    if (e instanceof ApiError && e.status === 404) {
      setNotFound(true);
      return;
    }
    if (e instanceof ApiError && e.status === 422) {
      // 서버가 값을 거절한 경우에도 어떤 값을 어떻게 고칠지 안내한다.
      setError(`${MESSAGES.invalid} ${pagesBelowReadText || pagesRangeText}`.trim());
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

  /** 유효하면 { value }, 아니면 어떤 값이 문제인지 알리는 { message }를 돌려준다. */
  function validate(): { value: number } | { message: string } {
    const t = title.trim();
    const a = author.trim();
    if (t.length < 1 || t.length > 100) {
      return { message: `${MESSAGES.invalid} 제목은 앞뒤 공백을 제외하고 1~100자로 입력해 주세요.` };
    }
    if (a.length < 1 || a.length > 80) {
      return { message: `${MESSAGES.invalid} 저자는 앞뒤 공백을 제외하고 1~80자로 입력해 주세요.` };
    }
    if (!/^\d+$/.test(totalPages.trim())) {
      return { message: `${MESSAGES.invalid} ${pagesRangeText}` };
    }
    const n = Number(totalPages.trim());
    if (n < 1 || n > 10000) {
      return { message: `${MESSAGES.invalid} ${pagesRangeText}` };
    }
    if (current && n < current.pages_read) {
      return { message: `${MESSAGES.invalid} ${pagesBelowReadText}` };
    }
    return { value: n };
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const result = validate();
    if ('message' in result) {
      setError(result.message);
      return;
    }
    const n = result.value;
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
                min={minPages}
                max={10000}
                aria-describedby="book-total-hint"
                value={totalPages}
                onChange={(e) => setTotalPages(e.target.value)}
              />
              <p id="book-total-hint" className="muted">
                {current && `현재 읽은 페이지 수: ${current.pages_read}쪽. `}
                {pagesRangeText}
              </p>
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
