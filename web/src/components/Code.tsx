import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands';
import { python } from '@codemirror/lang-python';
import { bracketMatching, HighlightStyle, indentUnit, syntaxHighlighting } from '@codemirror/language';
import { Annotation, Compartment, EditorState, RangeSetBuilder } from '@codemirror/state';
import { Decoration, EditorView, gutter, GutterMarker, keymap, lineNumbers } from '@codemirror/view';
import { tags as t } from '@lezer/highlight';
import { useEffect, useRef } from 'react';

const COLORS = HighlightStyle.define([
  { tag: [t.keyword, t.operatorKeyword, t.controlKeyword, t.definitionKeyword, t.moduleKeyword], color: 'var(--code-key)', fontWeight: '700' },
  { tag: [t.string, t.special(t.string)], color: 'var(--code-text)' }, { tag: [t.number, t.bool, t.null], color: 'var(--code-number)' },
  { tag: t.comment, color: 'var(--soft)', fontStyle: 'italic' }, { tag: [t.function(t.variableName), t.function(t.definition(t.variableName)), t.className], color: 'var(--code-name)' },
]);
class Bar extends GutterMarker { kind: string; constructor(kind: string) { super(); this.kind = kind; } eq(o: Bar) { return o.kind === this.kind; } toDOM() { const d = document.createElement('i'); d.className = `ran ${this.kind}`; return d; } }
/** Marks text that the page put in, so that it is not mistaken for typing. */
const PLACED = Annotation.define<boolean>();
const RAN = new Bar('yes'), MISSED = new Bar('no');

export type Marks = { lines: number[]; seen: number[] };
/** Python code. It can show which lines ran, point at one line, and be edited. */
export function Code({ value, first = 1, marks, point, label, onChange, tall }: { value: string; first?: number; marks?: Marks; point?: number; label: string; onChange?(v: string): void; tall?: boolean }) {
  const box = useRef<HTMLDivElement>(null), view = useRef<EditorView>(null), told = useRef(onChange), extra = useRef(new Compartment());
  told.current = onChange;
  const look = () => {
    const code = new Set(marks?.lines), seen = new Set(marks?.seen);
    return [
      lineNumbers({ formatNumber: (n) => String(n + first - 1) }),
      ...(marks ? [gutter({ class: 'cm-ran', lineMarker: (v, l) => { const n = v.state.doc.lineAt(l.from).number + first - 1; return code.has(n) ? (seen.has(n) ? RAN : MISSED) : null; } })] : []),
      EditorView.decorations.compute([], (s) => { const b = new RangeSetBuilder<Decoration>(), n = point ? point - first + 1 : 0; if (n >= 1 && n <= s.doc.lines) b.add(s.doc.line(n).from, s.doc.line(n).from, Decoration.line({ class: 'cm-point' })); return b.finish(); }),
    ];
  };
  useEffect(() => {
    const v = new EditorView({
      parent: box.current!,
      state: EditorState.create({ doc: value, extensions: [
        python(), indentUnit.of('    '), bracketMatching(), syntaxHighlighting(COLORS), extra.current.of(look()), EditorView.contentAttributes.of({ 'aria-label': label, tabindex: '0' }),
        ...(onChange ? [history(), keymap.of([...defaultKeymap, ...historyKeymap, indentWithTab]), EditorView.updateListener.of((u) => { if (u.docChanged && !u.transactions.some((x) => x.annotation(PLACED))) told.current?.(u.state.doc.toString()); })] : [EditorState.readOnly.of(true), EditorView.editable.of(false)]),
      ] }),
    });
    view.current = v;
    return () => v.destroy();
  }, [!onChange]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const v = view.current; if (v && v.state.doc.toString() !== value) v.dispatch({ changes: { from: 0, to: v.state.doc.length, insert: value }, annotations: PLACED.of(true) }); }, [value]);
  useEffect(() => { view.current?.dispatch({ effects: extra.current.reconfigure(look()) }); }, [first, marks, point]); // eslint-disable-line react-hooks/exhaustive-deps
  return <div className={`code${tall ? ' tall' : ''}${onChange ? ' edits' : ''}`} ref={box} />;
}
/** One line of code in running text. */
export const Bit = ({ children }: { children: string }) => <code className="bit">{children}</code>;
