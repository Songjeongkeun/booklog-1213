export type ReadingStatus = '읽을 예정' | '읽는 중' | '완독';

export interface Book {
  id: number;
  owner_account_id?: number;
  title: string;
  author: string;
  total_pages: number;
  pages_read: number;
  reading_status: ReadingStatus;
  updated_at: string;
}

export interface BookInput {
  title: string;
  author: string;
  total_pages: number;
}

export interface SessionInfo {
  login_id: string;
  csrf_token: string;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export const MESSAGES = {
  loginRequired: '로그인해 주세요.',
  forbidden: '요청을 처리할 수 없습니다.',
  notFound: '해당 도서를 찾을 수 없습니다.',
  duplicateId: '이미 사용 중인 아이디입니다.',
  invalid: '입력값을 확인해 주세요.',
  saveFailed: '저장에 실패했습니다. 다시 시도해 주세요.',
  loginFailed: '아이디 또는 비밀번호를 확인해 주세요.',
} as const;

const DEFAULT_MESSAGES: Record<number, string> = {
  401: MESSAGES.loginRequired,
  403: MESSAGES.forbidden,
  404: MESSAGES.notFound,
  409: MESSAGES.duplicateId,
  422: MESSAGES.invalid,
  500: MESSAGES.saveFailed,
};

/** HTTP 상태 코드를 화면에 표시할 한국어 안내 문구로 변환한다. */
export function messageForStatus(
  status: number,
  overrides: Record<number, string> = {},
): string {
  return overrides[status] ?? DEFAULT_MESSAGES[status] ?? MESSAGES.saveFailed;
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) return e.message;
  return MESSAGES.saveFailed;
}

let csrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

export function getCsrfToken(): string | null {
  return csrfToken;
}

const STATE_CHANGING = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  overrides?: Record<number, string>,
): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (STATE_CHANGING.has(method) && csrfToken) headers['X-CSRF-Token'] = csrfToken;

  let res: Response;
  try {
    res = await fetch(path, {
      method,
      headers,
      credentials: 'include',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, messageForStatus(0));
  }
  if (!res.ok) {
    throw new ApiError(res.status, messageForStatus(res.status, overrides));
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  signup: (login_id: string, password: string) =>
    request<{ id: number; login_id: string }>('POST', '/api/auth/signup', {
      login_id,
      password,
    }),
  login: (login_id: string, password: string) =>
    request<SessionInfo>(
      'POST',
      '/api/auth/login',
      { login_id, password },
      { 401: MESSAGES.loginFailed },
    ),
  logout: () => request<void>('POST', '/api/auth/logout'),
  me: () => request<SessionInfo>('GET', '/api/auth/me'),
  listBooks: () => request<{ items: Book[] }>('GET', '/api/books'),
  getBook: (id: string | number) => request<Book>('GET', `/api/books/${id}`),
  createBook: (input: BookInput) => request<Book>('POST', '/api/books', input),
  updateBook: (id: string | number, input: BookInput) =>
    request<Book>('PUT', `/api/books/${id}`, input),
  deleteBook: (id: string | number) => request<void>('DELETE', `/api/books/${id}`),
  saveProgress: (id: string | number, pages_read: number) =>
    request<Book>('PUT', `/api/books/${id}/progress`, { pages_read }),
};
