import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, api, messageForStatus, setCsrfToken } from './api';

function mockFetch(status: number, body?: unknown) {
  const fn = vi.fn(async () => {
    if (status === 204) return new Response(null, { status });
    return new Response(JSON.stringify(body ?? {}), {
      status,
      headers: { 'Content-Type': 'application/json' },
    });
  });
  vi.stubGlobal('fetch', fn);
  return fn;
}

describe('api client', () => {
  beforeEach(() => setCsrfToken(null));
  afterEach(() => vi.unstubAllGlobals());

  it('maps error statuses to Korean messages', () => {
    expect(messageForStatus(401)).toBe('로그인해 주세요.');
    expect(messageForStatus(403)).toBe('요청을 처리할 수 없습니다.');
    expect(messageForStatus(404)).toBe('해당 도서를 찾을 수 없습니다.');
    expect(messageForStatus(409)).toBe('이미 사용 중인 아이디입니다.');
    expect(messageForStatus(422)).toBe('입력값을 확인해 주세요.');
    expect(messageForStatus(500)).toBe('저장에 실패했습니다. 다시 시도해 주세요.');
  });

  it('uses the login-specific message for 401 on login (AC-002-02)', async () => {
    mockFetch(401);
    await expect(api.login('alice01', 'wrong-pass')).rejects.toMatchObject({
      status: 401,
      message: '아이디 또는 비밀번호를 확인해 주세요.',
    });
  });

  it('attaches X-CSRF-Token only to state-changing requests (AC-003-01)', async () => {
    setCsrfToken('token-123');
    const fn = mockFetch(204);
    await api.logout();
    const [, init] = fn.mock.calls[0] as unknown as [string, RequestInit];
    expect((init.headers as Record<string, string>)['X-CSRF-Token']).toBe('token-123');
    expect(init.credentials).toBe('include');

    const fn2 = mockFetch(200, { items: [] });
    await api.listBooks();
    const [, init2] = fn2.mock.calls[0] as unknown as [string, RequestInit];
    expect((init2.headers as Record<string, string>)['X-CSRF-Token']).toBeUndefined();
  });

  it('throws ApiError with status for 404 and 422 (AC-005-01, AC-008-02)', async () => {
    mockFetch(404);
    await expect(api.getBook(1)).rejects.toBeInstanceOf(ApiError);
    mockFetch(422);
    await expect(api.saveProgress(1, -1)).rejects.toMatchObject({
      status: 422,
      message: '입력값을 확인해 주세요.',
    });
  });

  it('converts network failure to the save failure message', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('net'))));
    await expect(api.me()).rejects.toMatchObject({
      message: '저장에 실패했습니다. 다시 시도해 주세요.',
    });
  });
});
