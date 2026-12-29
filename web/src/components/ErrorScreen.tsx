import { Component, type ReactNode } from 'react';
import { OWNER } from '../lib/owner.ts';

/** Shown instead of a blank page when something breaks. The saved work are not touched. */
export class ErrorScreen extends Component<{ children: ReactNode }, { broken: boolean }> {
  state = { broken: false };
  static getDerivedStateFromError() { return { broken: true }; }
  render() {
    if (!this.state.broken) return this.props.children;
    return (
      <main className="app broken">
        <h1>Something went wrong</h1>
        <p>Your work is still saved in this browser. Reload the page to continue.</p>
        <p><button type="button" className="btn" onClick={() => { history.replaceState(null, '', location.pathname); location.reload(); }}>Reload</button> <a className="btn" href={`mailto:${OWNER.email}?subject=TestPilot%20problem`}>Report the problem</a></p>
      </main>
    );
  }
}
