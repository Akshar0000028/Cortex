import { describe, it, expect, vi, afterEach } from 'vitest';
import { api, duration, money } from './api';
afterEach(() => vi.unstubAllGlobals());
describe('telemetry display and API failures', () => {
    it('preserves unknown pricing', () => { expect(money(null)).toBe('Unpriced'); expect(money('0')).toBe('$0.0000'); });
    it('formats durations', () => { expect(duration(120)).toBe('120ms'); expect(duration(1500)).toBe('1.50s'); });
    it('surfaces authorization failures', async () => { vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 403, json: async () => ({ detail: 'Project access denied' }) })); await expect(api('/v1/traces')).rejects.toThrow('Project access denied'); });
});
