export type Span = {id: string; parent_id?: string; name: string; kind: string; started: string; duration_ms: number; status: 'success' | 'error'; input?: unknown; output?: unknown};
export type Trace = {id: string; agent: string; environment: string; started: string; status: 'success' | 'error'; spans: Span[]};
/** Explicit batch exporter. Context/decorator support is provided by the Python SDK. */
export class Cortex {
  constructor(private endpoint: string, private apiKey: string) {}
  async send(traces: Trace[]): Promise<boolean> {
    try {
      const response = await fetch(`${this.endpoint}/v1/ingest`, {method: 'POST', headers: {'Content-Type': 'application/json', Authorization: `Bearer ${this.apiKey}`}, body: JSON.stringify({traces}), signal: AbortSignal.timeout(5000)});
      return response.ok;
    } catch { return false; }
  }
}
