export function apiBase(value: string | undefined, hostname: string) {
  const local = ['localhost', '127.0.0.1', '[::1]'].includes(hostname)
  const raw = value?.trim()
  if (!raw) return local ? '' : null
  try {
    const url = new URL(raw)
    if (url.username || url.password || url.pathname !== '/' || url.search || url.hash) return null
    if (url.protocol === 'https:' || (local && url.protocol === 'http:' &&
        ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname))) return url.origin
  } catch { /* Fail closed on a malformed deployment URL. */ }
  return null
}

export function authHeaders(code: string): Record<string, string> {
  return code ? { Authorization: 'Bearer ' + code } : {}
}
