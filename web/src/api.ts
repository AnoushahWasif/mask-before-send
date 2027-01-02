export type Find = { kind: string; start: number; end: number; label: string };
export type Hidden = { session: string; text: string; finds: Find[]; names_hidden: boolean };
export type Kind = 'PERSON' | 'ADDRESS' | 'PK_PHONE' | 'PK_ACCOUNT' | 'OTHER';
export type Also = { text: string; kind: Kind };

/** Something to show as it is. The service writes these messages for people. */
export class Problem extends Error {}

export const explain = (error: unknown) => (error instanceof Problem ? error.message : 'Something went wrong on this page.');

const NOT_RUNNING = new Problem("Can't reach the service. Is it still running in the terminal?");

export class Api {
  constructor(private token: string) {}

  private async post(path: string, body: unknown, options: RequestInit = {}): Promise<Response> {
    let response: Response;
    try {
      response = await fetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${this.token}` },
        body: JSON.stringify(body),
        ...options,
      });
    } catch (error) {
      if (options.signal?.aborted) throw error;
      throw NOT_RUNNING;
    }
    if (response.ok) return response;
    const reply: unknown = await response.json().catch(() => null);
    const message = (reply as { message?: unknown } | null)?.message;
    throw new Problem(typeof message === 'string' ? message : 'Something went wrong.');
  }

  async hide(text: string, also: Also[], leave: string[]): Promise<Hidden> {
    return (await this.post('/mask', { text, also, leave })).json() as Promise<Hidden>;
  }

  async restore(session: string, text: string): Promise<string> {
    return ((await (await this.post('/restore', { session, text })).json()) as { text: string }).text;
  }

  /** Also works while the page is closing. Nothing to do about it when it fails: they expire anyway. */
  forget(session: string): void {
    void this.post('/forget', { session }, { keepalive: true }).catch(() => undefined);
  }

  /** Calls `onText` with each new bit. Throws when the answer breaks off, also when it just stops. */
  async ask(session: string, onText: (text: string) => void, signal: AbortSignal): Promise<void> {
    const response = await this.post('/chat', { session }, { signal });
    for await (const line of lines(response.body!, signal)) {
      const part = JSON.parse(line) as { text?: string; done?: boolean; message?: string };
      if (part.text) onText(part.text);
      if (part.done) return;
      if (part.message) throw new Problem(part.message);
    }
    throw new Problem('The answer stopped in the middle.');
  }
}

async function* lines(body: ReadableStream<Uint8Array>, signal: AbortSignal): AsyncGenerator<string> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let held = '';
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      held += decoder.decode(value, { stream: true });
      const whole = held.split('\n');
      held = whole.pop()!;
      yield* whole.filter(Boolean);
    }
  } catch (error) {
    throw signal.aborted ? error : new Problem('The answer stopped in the middle.');
  } finally {
    void reader.cancel().catch(() => undefined);
  }
}
