export async function api(path, body, method) {
    const response = await fetch(`/api${path}`, { credentials: 'include', method: method || (body ? 'POST' : 'GET'), headers: { 'Content-Type': 'application/json' }, ...(body ? { body: JSON.stringify(body) } : {}) });
    if (!response.ok) {
        let message = `Request failed (${response.status})`;
        try {
            const data = await response.json();
            message = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
        }
        catch { }
        throw new Error(message);
    }
    return response.json();
}
export const money = (value) => value === null ? 'Unpriced' : `$${Number(value).toFixed(4)}`;
export const duration = (ms) => ms < 1000 ? `${Math.round(ms)}ms` : `${(ms / 1000).toFixed(2)}s`;
