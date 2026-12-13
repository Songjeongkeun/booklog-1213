import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ApiError, MESSAGES, api, errorMessage, type Book } from '../api';
import { useAuth } from '../AuthContext';

function badgeClass(status: string): string {
  if (status === '완독') return 'badge done';
  if (status === '읽는 중') return 'badge reading';
  return 'badge planned';
}

export default function BookDetailPage() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const auth = useAuth();

  const [book, setBook] = useState<Book | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [pagesInput, setPagesInput] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);

  const cardRef = useRef<HTMLDivElement | null>(null);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const deleteBtnRef = useRef<HTMLButtonElement | null>(null);
  const busyRef = useRef(false);
  busyRef.current = busy;

  function handleError(e: unknown) {
    if (e instanceof ApiError && e.status === 401) {
      auth.expire();
      return;
    }
    if (e instanceof ApiError && e.status === 404) {
      setNotFound(true);
      setBook(null);
      return;
    }
    setError(errorMessage(e));
  }

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setNotFound(false);
    setError(null);
    setConfirming(false);
    api
      .getBook(id)
      .then((b) => {
        if (cancelled) return;
        setBook(b);
        setPagesInput(String(b.pages_read));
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

  // 삭제 확인창이 열려 있는 동안 키보드 초점과 조작을 확인창 안에 가둔다.
  useEffect(() => {
    if (!confirming) return;
    const card = cardRef.current;
    const dialog = dialogRef.current;
    const opener = document.activeElement as HTMLElement | null;
    // 뒤쪽 화면은 초점과 보조기기 접근에서 제외한다.
    if (card) {
      card.setAttribute('inert', '');
      card.setAttribute('aria-hidden', 'true');
    }
    const focusables = (): HTMLElement[] =>
      dialog
        ? Array.from(dialog.querySelectorAll<HTMLElement>('button:not([disabled])'))
        : [];
    // 처음 초점은 안전한 '삭제 취소' 버튼에 둔다.
    const first = focusables();
    (first[first.length - 1] ?? dialog)?.focus();

    function onKeyDown(ev: KeyboardEvent) {
      if (ev.key === 'Escape') {
        ev.preventDefault();
        if (!busyRef.current) setConfirming(false);
        return;
      }
      if (ev.key === 'Tab') {
        const items = focusables();
        if (items.length === 0) {
          ev.preventDefault();
          dialog?.focus();
          return;
        }
        const firstEl = items[0];
        const lastEl = items[items.length - 1];
        const active = document.activeElement as HTMLElement | null;
        const inside = !!active && !!dialog && dialog.contains(active);
        if (ev.shiftKey) {
          if (!inside || active === firstEl) {
            ev.preventDefault();
            lastEl.focus();
          }
        } else if (!inside || active === lastEl) {
          ev.preventDefault();
          firstEl.focus();
        }
        return;
      }
      if (ev.key === 'Enter') {
        // 확인창 밖(배경)에서 Enter가 실행되지 않도록 막는다.
        const active = document.activeElement as HTMLElement | null;
        if (!active || !dialog || !dialog.contains(active)) {
          ev.preventDefault();
          focusables().pop()?.focus();
        }
      }
    }
    function onFocusIn(ev: FocusEvent) {
      const t = ev.target as Node | null;
      if (dialog && t && !dialog.contains(t)) {
        focusables().pop()?.focus();
      }
    }
    document.addEventListener('keydown', onKeyDown, true);
    document.addEventListener('focusin', onFocusIn);
    return () => {
      document.removeEventListener('keydown', onKeyDown, true);
      document.removeEventListener('focusin', onFocusIn);
      if (card) {
        card.removeAttribute('inert');
        card.removeAttribute('aria-hidden');
      }
      // 닫히면 확인창을 연 버튼으로 초점을 돌려준다.
      (deleteBtnRef.current ?? opener)?.focus();
    };
  }, [confirming]);

  async function onSaveProgress(e: FormEvent) {
    e.preventDefault();
    if (!book || busy) return;
    const raw = pagesInput.trim();
    // 누락·소수·범위 밖이면 기존 값과 상태를 유지한 채 오류만 안내한다.
    if (!/^\d+$/.test(raw) || Number(raw) > book.total_pages) {
      setError(MESSAGES.invalid);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const saved = await api.saveProgress(id, Number(raw));
      setBook(saved);
      setPagesInput(String(saved.pages_read));
    } catch (err) {
      handleError(err);
    } finally {
      setBusy(false);
    }
  }

  async function onConfirmDelete() {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteBook(id);
      navigate('/', { replace: true });
    } catch (err) {
      setConfirming(false);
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

  return (
    <main className="page">
      <div className="card" ref={cardRef}>
        <h1>도서 상세</h1>
        {loading && <p className="muted">불러오는 중...</p>}
        {notFound && (
          <p className="error" role="alert">
            {MESSAGES.notFound}
          </p>
        )}
        {book && (
          <>
            <dl className="detail">
              <dt>제목</dt>
              <dd>{book.title}</dd>
              <dt>저자</dt>
              <dd>{book.author}</dd>
              <dt>전체 페이지 수</dt>
              <dd>{book.total_pages}</dd>
              <dt>읽은 페이지 수</dt>
              <dd>{book.pages_read}</dd>
              <dt>독서 상태</dt>
              <dd>
                <span className={badgeClass(book.reading_status)}>{book.reading_status}</span>
              </dd>
            </dl>
            <form onSubmit={onSaveProgress} noValidate>
              <div className="field">
                <label htmlFor="pages-read">읽은 페이지 수 입력</label>
                <input
                  id="pages-read"
                  type="number"
                  inputMode="numeric"
                  min={0}
                  max={book.total_pages}
                  step={1}
                  value={pagesInput}
                  onChange={(e) => setPagesInput(e.target.value)}
                />
              </div>
              <button type="submit" className="primary" disabled={busy}>
                진행 상태 저장
              </button>
            </form>
          </>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          {book && (
            <>
              <button onClick={() => navigate(`/books/${id}/edit`)}>수정</button>
              <button
                ref={deleteBtnRef}
                className="danger"
                onClick={() => setConfirming(true)}
                disabled={busy}
              >
                삭제
              </button>
            </>
          )}
          <button onClick={() => navigate('/')}>목록</button>
          <button onClick={onLogout}>로그아웃</button>
        </div>
      </div>

      {confirming && (
        <div className="dialog-backdrop">
          <div
            className="dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-msg"
            tabIndex={-1}
            ref={dialogRef}
          >
            <p id="delete-msg">
              이 도서를 삭제하시겠습니까? 삭제하면 도서와 독서 진행 정보가 영구 삭제됩니다.
            </p>
            <div className="actions">
              <button className="danger" onClick={onConfirmDelete} disabled={busy}>
                삭제 확인
              </button>
              <button onClick={() => setConfirming(false)} disabled={busy}>
                삭제 취소
              </button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
