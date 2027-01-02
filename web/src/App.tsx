import { useEffect, useId, useRef, useState, type FormEvent } from 'react';

import { explain, type Also, type Api, type Hidden, type Kind } from './api';
import { Answers } from './Answers';
import { details, labelled, linesOf, pieces, type Part } from './text';

const MOST = 20_000;
const KINDS: { value: Kind; label: string }[] = [
  { value: 'PERSON', label: 'Name' },
  { value: 'ADDRESS', label: 'Address' },
  { value: 'PK_PHONE', label: 'Phone number' },
  { value: 'PK_ACCOUNT', label: 'Account number' },
  { value: 'OTHER', label: 'Something else' },
];

export function App({ api }: { api: Api | null }) {
  return (
    <>
      <header>
        <h1>
          <span className="bar">mask</span> before send
        </h1>
        <p>Runs on this computer</p>
      </header>
      <main>{api ? <Tool api={api} /> : <NoToken />}</main>
    </>
  );
}

function NoToken() {
  return (
    <section className="card">
      <h2>Open it from the terminal</h2>
      <p>
        Use the whole address that <code>mask-before-send</code> printed when it started, with the part after the #. It changes at every start, so that other
        websites and programs can&apos;t use it.
      </p>
    </section>
  );
}

type Corrections = { also: Also[]; leave: string[] };
const NONE: Corrections = { also: [], leave: [] };

function Tool({ api }: { api: Api }) {
  const [text, setText] = useState('');
  const [corrections, setCorrections] = useState(NONE);
  const [hidden, setHidden] = useState<Hidden | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');
  const session = useRef('');
  const id = useId();

  const switchTo = (next: string) => {
    if (session.current && session.current !== next) api.forget(session.current);
    session.current = next;
  };
  useEffect(() => {
    const leaving = () => session.current && api.forget(session.current);
    window.addEventListener('pagehide', leaving);
    return () => window.removeEventListener('pagehide', leaving);
  }, [api]);

  async function hide(asked: Corrections) {
    // Corrections for a text that was edited since don't count any more.
    const next = { also: asked.also.filter((one) => text.includes(one.text)), leave: asked.leave.filter((one) => text.includes(one)) };
    setBusy(true);
    setProblem('');
    try {
      const result = await api.hide(text, next.also, next.leave);
      switchTo(result.session);
      setHidden(result);
      setCorrections(next);
    } catch (error) {
      setProblem(explain(error));
    } finally {
      setBusy(false);
    }
  }

  function edit() {
    switchTo('');
    setHidden(null);
    setProblem('');
  }

  const tooLong = Array.from(text).length > MOST;
  return (
    <>
      <section className="card">
        <div className="head">
          <h2>{hidden ? 'Your text' : 'What do you want to ask?'}</h2>
          {hidden && (
            <button type="button" onClick={edit} disabled={busy}>
              Edit text
            </button>
          )}
        </div>
        {hidden ? (
          <div data-original>
            <Lines parts={pieces(text, hidden.finds).map((piece) => ({ text: piece.text, special: Boolean(piece.find) }))} look="found" />
          </div>
        ) : (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void hide(corrections);
            }}
          >
            <label htmlFor={id}>Your question, with the message or letter it is about</label>
            <textarea id={id} dir="auto" rows={9} value={text} onChange={(event) => setText(event.target.value)} />
            {tooLong && <p className="problem">At most {MOST.toLocaleString('en-US')} characters at a time.</p>}
            <button className="primary" disabled={busy || tooLong || !text.trim()}>
              {busy ? 'Looking for details…' : 'Hide the details'}
            </button>
          </form>
        )}
        {problem && (
          <p className="problem" role="alert">
            {problem}
          </p>
        )}
      </section>
      {hidden && (
        <>
          <section className="card sent">
            <h2>What the AI gets</h2>
            {!hidden.names_hidden && <p className="warning">Names of people are not hidden. The service was started without them.</p>}
            <div data-testid="sent">
              <Lines parts={labelled(hidden.text, hidden.finds).map((part) => ({ text: part.text, special: part.label }))} look="bar" />
            </div>
          </section>
          <Check text={text} hidden={hidden} corrections={corrections} busy={busy} onChange={(next) => void hide(next)} />
          <Answers key={hidden.session} api={api} hidden={hidden} busy={busy} />
        </>
      )}
    </>
  );
}

/** Every line finds its own direction. Details are kept apart from it, or a number in Urdu text would be shown back to front. */
function Lines({ parts, look }: { parts: Part[]; look: string }) {
  return linesOf(parts).map((line, index) => (
    <p key={index} dir="auto" className="text">
      {line.length === 0 && <br />}
      {line.map((part, place) =>
        part.special ? (
          <bdi key={place} className={look}>
            {part.text}
          </bdi>
        ) : (
          <span key={place}>{part.text}</span>
        ),
      )}
    </p>
  ));
}

type CheckProps = { text: string; hidden: Hidden; corrections: Corrections; busy: boolean; onChange: (next: Corrections) => void };

function Check({ text, hidden, corrections, busy, onChange }: CheckProps) {
  const { also, leave } = corrections;
  const [missed, setMissed] = useState('');
  const [kind, setKind] = useState<Kind>('PERSON');
  const found = details(text, hidden.finds);
  const wanted = missed.trim();
  const isThere = text.includes(wanted);

  useEffect(() => {
    const onSelect = () => {
      const selection = document.getSelection();
      const chosen = selection?.toString().trim() ?? '';
      const inside = selection?.anchorNode?.parentElement?.closest('[data-original]');
      if (inside && chosen.length > 1 && text.includes(chosen)) setMissed(chosen);
    };
    document.addEventListener('selectionchange', onSelect);
    return () => document.removeEventListener('selectionchange', onSelect);
  }, [text]);

  function hideToo(event: FormEvent) {
    event.preventDefault();
    onChange({ also: [...also.filter((one) => one.text !== wanted), { text: wanted, kind }], leave: leave.filter((one) => one !== wanted) });
    setMissed('');
  }
  const show = (value: string) => onChange({ also: also.filter((one) => one.text !== value), leave: [...new Set([...leave, value])] });

  return (
    <section className="card">
      <h2>Check it before you send it</h2>
      <p>It finds most details, not all of them. Read the text once more.</p>
      {found.length === 0 ? (
        <p>No details found.</p>
      ) : (
        <ul className="details">
          {found.map(({ find, value }) => (
            <li key={find.label}>
              <span className="bar">{find.label.slice(1, -1)}</span>
              <bdi>{value}</bdi>
              {find.kind === 'LABEL_LOOKALIKE' ? (
                <small>looked like a label</small>
              ) : (
                <button type="button" disabled={busy} onClick={() => show(value)} aria-label={`Don't hide ${value}`}>
                  Don&apos;t hide
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {leave.length > 0 && (
        <>
          <h3>Not hidden, because you said so</h3>
          <ul className="details">
            {leave.map((value) => (
              <li key={value}>
                <bdi>{value}</bdi>
                <button type="button" disabled={busy} onClick={() => onChange({ also, leave: leave.filter((one) => one !== value) })} aria-label={`Hide ${value} again`}>
                  Hide again
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
      <form className="missed" onSubmit={hideToo}>
        <label>
          Missed something? Select it in your text, or type it
          <input dir="auto" value={missed} maxLength={500} autoComplete="off" onChange={(event) => setMissed(event.target.value)} />
        </label>
        <label>
          It is a
          <select value={kind} onChange={(event) => setKind(event.target.value as Kind)}>
            {KINDS.map((one) => (
              <option key={one.value} value={one.value}>
                {one.label}
              </option>
            ))}
          </select>
        </label>
        <button disabled={busy || wanted.length < 2 || !isThere}>Hide it too</button>
        {wanted && !isThere && <p className="problem">That isn&apos;t in your text. It has to be written the same way.</p>}
      </form>
    </section>
  );
}
