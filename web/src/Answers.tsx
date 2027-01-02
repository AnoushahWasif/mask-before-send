import { useEffect, useRef, useState } from 'react';

import { explain, type Api, type Hidden } from './api';

type State = 'idle' | 'writing' | 'done' | 'stopped';

/** Plain text on purpose. A link or a picture in an answer could carry a restored detail to someone else. */
function Answer({ text, writing = false }: { text: string; writing?: boolean }) {
  return (
    <p className="text answer" aria-busy={writing} data-testid="answer">
      {text}
    </p>
  );
}

export function Answers({ api, hidden, busy }: { api: Api; hidden: Hidden; busy: boolean }) {
  const [state, setState] = useState<State>('idle');
  const [answer, setAnswer] = useState('');
  const [problem, setProblem] = useState('');
  const [copied, setCopied] = useState('');
  const asking = useRef<AbortController | null>(null);
  useEffect(() => () => asking.current?.abort(), []);

  async function ask() {
    const stop = new AbortController();
    asking.current = stop;
    setState('writing');
    setAnswer('');
    setProblem('');
    try {
      await api.ask(hidden.session, (more) => setAnswer((before) => before + more), stop.signal);
      setState('done');
    } catch (error) {
      setState('stopped');
      if (!stop.signal.aborted) setProblem(explain(error));
    }
  }

  async function copy(what: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(what);
    } catch {
      setCopied('');
      setProblem("Couldn't copy. Select the text and copy it yourself.");
    }
  }

  return (
    <>
      <section className="card">
        <h2>Ask</h2>
        <div className="buttons">
          {state === 'writing' ? (
            <button type="button" onClick={() => asking.current?.abort()}>
              Stop
            </button>
          ) : (
            <button type="button" className="primary" disabled={busy} onClick={() => void ask()}>
              {state === 'idle' ? 'Ask the AI on this computer' : 'Ask again'}
            </button>
          )}
          <button type="button" disabled={busy} onClick={() => void copy('sent', hidden.text)}>
            {copied === 'sent' ? 'Copied' : 'Copy for another AI'}
          </button>
        </div>
        {state === 'writing' && !answer && <p role="status">Waiting for the first words. A small model can take a minute.</p>}
        {answer && <Answer text={answer} writing={state === 'writing'} />}
        {state === 'stopped' && !problem && <p role="status">Stopped.</p>}
        {problem && (
          <p className="problem" role="alert">
            {problem}
          </p>
        )}
        {state === 'done' && (
          <button type="button" onClick={() => void copy('answer', answer)}>
            {copied === 'answer' ? 'Copied' : 'Copy the answer'}
          </button>
        )}
      </section>
      <PasteBack api={api} session={hidden.session} />
    </>
  );
}

function PasteBack({ api, session }: { api: Api; session: string }) {
  const [text, setText] = useState('');
  const [restored, setRestored] = useState('');
  const [problem, setProblem] = useState('');

  async function restore() {
    setProblem('');
    setRestored('');
    try {
      setRestored(await api.restore(session, text));
    } catch (error) {
      setProblem(explain(error));
    }
  }

  return (
    <section className="card">
      <h2>Got an answer from another AI?</h2>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void restore();
        }}
      >
        <label>
          Paste it here to put the details back
          <textarea dir="auto" rows={4} value={text} onChange={(event) => setText(event.target.value)} />
        </label>
        <button disabled={!text.trim()}>Put the details back</button>
      </form>
      {restored && <Answer text={restored} />}
      {problem && (
        <p className="problem" role="alert">
          {problem}
        </p>
      )}
    </section>
  );
}
