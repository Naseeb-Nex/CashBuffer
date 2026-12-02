import { POST } from './route';
import { NextRequest } from 'next/server';
import { describe, expect, test, vi, beforeEach } from 'vitest';

const mockFetch = vi.fn();

beforeEach(() => {
  global.fetch = mockFetch;
  vi.stubEnv('BACKEND_URL', 'http://mock-backend');
  vi.stubEnv('NODE_ENV', 'test');
});

describe('Local Register API', () => {
  test('successful registration sets cookies correctly', async () => {
    const mockResponse = {
      accessToken: 'test-access',
      refreshToken: 'test-refresh'
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: () => Promise.resolve(mockResponse)
    });

    const request = new NextRequest('http://localhost/api/local/register', {
      method: 'POST',
      body: JSON.stringify({ email: 'test@example.com', password: 'password' })
    });

    const response = await POST(request);
    const responseData = await response.json();

    expect(responseData).toEqual(mockResponse);
    expect(response.status).toBe(200);
    expect(response.headers.get('Set-Cookie')).toContain('cb_access=test-access; HttpOnly; SameSite=Lax; Max-Age=900; Path=/');
    expect(response.headers.get('Set-Cookie')).toContain('cb_refresh=test-refresh; HttpOnly; SameSite=Strict; Max-Age=1209600; Path=/api/auth');
  });

  test('failed registration returns error with status', async () => {
    const mockError = { message: 'Email already in use' };

    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 400,
      json: () => Promise.resolve(mockError)
    });

    const request = new NextRequest('http://localhost/api/local/register', {
      method: 'POST',
      body: JSON.stringify({ email: 'test@example.com', password: 'password' })
    });

    const response = await POST(request);
    const responseData = await response.json();

    expect(responseData).toEqual({ error: 'Email already in use' });
    expect(response.status).toBe(400);
  });
});