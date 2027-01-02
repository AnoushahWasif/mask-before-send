import { act, cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import { Api, type Hidden } from '../src/api';
import { App } from '../src/App';

const PHONE = '0300-0000000';
const TEXT = `Sana, call ${PHONE}`;
const user = userEvent.setup();
type Call = { path: string; body: Record<string, unknown>; init: RequestInit };
let calls: Call[];
let reply: Record<string, (call: Call) => Response | Promise<Response>>;

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
const hidden = (session = 's1'): Hidden => ({
  session,
  text: 'Sana, call [PHONE_1]',
  finds: [{ kind: 'PK_PHONE', start: 11, end: 23, label: '[PHONE_1]' }],
  names_hidden: true,
});

beforeEach(() => {
  calls = [];
  let count = 0;
  reply = { '/mask': () => json(hidden(`s${++count}`)), '/forget': () => json({ forgotten: true }) };
  vi.stubGlobal('fetch', (path: string, init: RequestInit) => {
    const call = { path, body: JSON.parse(init.body as string) as Record<string, unknown>, init };
    calls.push(call);
    return Promise.resolve(reply[path]!(call));
  });
});
afterEach(cleanup);

const button = (name: string | RegExp) => screen.getByRole('button', { name });
const to = (path: string) => calls.filter((call) => call.path === path).map((call) => call.body);
async function start(text = TEXT) {
  render(<App api={new Api('t')} />);
  await user.click(screen.getByRole('textbox'));
  await user.paste(text);
  await user.click(button('Hide the details'));
  return screen.findByText('What the AI gets');
}

/** An answer that is written bit by bit, when the test says so. */
function stream() {
  let control!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (control = c) });
  reply['/chat'] = ({ init }) => {
    init.signal!.addEventListener('abort', () => control.error(new DOMException('stop', 'AbortError')));
    return new Response(body);
  };
  const send = (text: string) => act(async () => void (control.enqueue(new TextEncoder().encode(text)), await new Promise((done) => setTimeout(done, 5))));
  return { send, end: () => act(async () => void (control.close(), await new Promise((done) => setTimeout(done, 5)))) };
}

it('says where to find the address when there is no token', () => {
  render(<App api={null} />);
  expect(screen.getByText('Open it from the terminal')).toBeVisible();
  expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
});

it('shows exactly what the AI gets', async () => {
  await start();
  expect(screen.getByTestId('sent')).toHaveTextContent(/^Sana, call \[PHONE_1\]$/);
  expect(calls[0]!.init.headers).toMatchObject({ Authorization: 'Bearer t' });
});

it('hides what was missed, leaves what was fine, and can take both back', async () => {
  await start();
  await user.type(screen.getByLabelText(/Missed something/), 'sana');
  expect(screen.getByText(/isn't in your text/)).toBeVisible();
  expect(button('Hide it too')).toBeDisabled();
  await user.clear(screen.getByLabelText(/Missed something/));
  await user.type(screen.getByLabelText(/Missed something/), ' Sana ');
  await user.click(button('Hide it too'));
  const sana = { text: 'Sana', kind: 'PERSON' };
  expect(to('/mask').at(-1)).toEqual({ text: TEXT, also: [sana], leave: [] });
  await user.click(button(`Don't hide ${PHONE}`));
  expect(to('/mask').at(-1)).toEqual({ text: TEXT, also: [sana], leave: [PHONE] });
  await user.click(button(`Hide ${PHONE} again`));
  expect(to('/mask').at(-1)).toEqual({ text: TEXT, also: [sana], leave: [] });
  expect(to('/forget')).toEqual([{ session: 's1' }, { session: 's2' }, { session: 's3' }]);
});

it('forgets corrections that no longer fit an edited text', async () => {
  await start();
  await user.click(button(`Don't hide ${PHONE}`));
  await user.click(button('Edit text'));
  expect(screen.queryByText('What the AI gets')).not.toBeInTheDocument();
  await user.clear(screen.getByRole('textbox'));
  await user.type(screen.getByRole('textbox'), 'Something new');
  await user.click(button('Hide the details'));
  expect(to('/mask').at(-1)).toEqual({ text: 'Something new', also: [], leave: [] });
});

it('takes a detail that was selected in the text', async () => {
  await start();
  const original = document.querySelector('[data-original] span')!.firstChild!;
  act(() => {
    document.getSelection()!.setBaseAndExtent(original, 0, original, 4);
    document.dispatchEvent(new Event('selectionchange'));
  });
  expect(screen.getByLabelText(/Missed something/)).toHaveValue('Sana');
});

it('keeps showing nothing when hiding fails', async () => {
  reply['/mask'] = () => json({ error: 'not_hidden', message: 'Hiding failed, so nothing was sent.' }, 500);
  render(<App api={new Api('t')} />);
  await user.type(screen.getByRole('textbox'), 'hello');
  await user.click(button('Hide the details'));
  expect(await screen.findByRole('alert')).toHaveTextContent('Hiding failed, so nothing was sent.');
  expect(screen.queryByText('What the AI gets')).not.toBeInTheDocument();
});

it('warns when names are left visible', async () => {
  reply['/mask'] = () => json({ ...hidden(), names_hidden: false });
  await start();
  expect(screen.getByText(/Names of people are not hidden/)).toBeVisible();
});

it('shows an answer while it is written, as text and not as a page', async () => {
  const answer = stream();
  await start();
  await user.click(button(/^Ask the AI/));
  expect(to('/chat')).toEqual([{ session: 's1' }]);
  // Cut in the middle of a line, and in the middle of a letter.
  const [first, second] = ['{"text": "Call <img src=x> [me](http://x.example) ', `${PHONE}"}\n{"te`];
  await answer.send(first);
  await answer.send(second);
  expect(screen.getByTestId('answer')).toHaveTextContent(`Call <img src=x> [me](http://x.example) ${PHONE}`);
  expect(screen.getByTestId('answer').querySelector('*')).toBeNull();
  await answer.send('xt": " now"}\n{"done": true}\n');
  expect(screen.getByTestId('answer')).toHaveTextContent(/now$/);
  expect(button('Copy the answer')).toBeVisible();
});

it('says so when an answer breaks off, and keeps what there is', async () => {
  const answer = stream();
  await start();
  await user.click(button(/^Ask the AI/));
  await answer.send('{"text": "Call"}\n');
  await answer.end();
  expect(screen.getByRole('alert')).toHaveTextContent('stopped in the middle');
  expect(screen.getByTestId('answer')).toHaveTextContent('Call');
  expect(screen.queryByRole('button', { name: 'Copy the answer' })).not.toBeInTheDocument();
});

it('stops on request without calling it a problem', async () => {
  const answer = stream();
  await start();
  await user.click(button(/^Ask the AI/));
  await answer.send('{"text": "Call"}\n');
  await user.click(button('Stop'));
  expect(await screen.findByText('Stopped.')).toBeVisible();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('puts the details back into an answer from elsewhere', async () => {
  reply['/restore'] = ({ body }) => (body.session === 's1' ? json({ text: `Call ${PHONE}` }) : json({ message: 'no' }, 404));
  await start();
  await user.type(screen.getByLabelText(/Paste it here/), 'Call [[PHONE_1]');
  await user.click(button('Put the details back'));
  expect(to('/restore')).toEqual([{ session: 's1', text: 'Call [PHONE_1]' }]);
  expect(await within(screen.getByText('Got an answer from another AI?').closest('section')!).findByTestId('answer')).toHaveTextContent(`Call ${PHONE}`);
});

it('explains when the service is gone', async () => {
  await start();
  vi.stubGlobal('fetch', () => Promise.reject(new TypeError('Failed to fetch')));
  await user.click(button(/^Ask the AI/));
  expect(await screen.findByRole('alert')).toHaveTextContent('Is it still running');
});

it('forgets the details when the page is closed', async () => {
  await start();
  window.dispatchEvent(new Event('pagehide'));
  expect(to('/forget')).toEqual([{ session: 's1' }]);
  expect(calls.at(-1)!.init.keepalive).toBe(true);
});
