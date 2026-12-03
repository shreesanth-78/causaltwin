import { Component, Fragment } from 'react'
import type { ErrorInfo, ReactNode } from 'react'

import { errors as copy } from '../content'
import { Icon } from './icons'

type State = { error: Error | null; attempt: number }

/** Contains a render error to one page and offers a reload, instead of blanking the app. */
export default class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { error: null, attempt: 0 }

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Panel error', error, info.componentStack)
  }

  render() {
    // A keyed fragment (not a wrapper element) keeps the page's own layout spacing intact.
    if (!this.state.error) return <Fragment key={this.state.attempt}>{this.props.children}</Fragment>
    return (
      <section role="alert" className="rounded-2xl border border-rose-200 bg-rose-50/60 p-6">
        <div className="flex items-center gap-3">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-rose-100 text-rose-600">
            <Icon name="alert" />
          </span>
          <div>
            <div className="font-semibold text-slate-900">{copy.pageTitle}</div>
            <p className="text-sm text-slate-600">{copy.pageText}</p>
          </div>
        </div>
        <pre className="mt-3 overflow-x-auto rounded-lg bg-white/70 p-3 text-xs text-rose-700">{this.state.error.message}</pre>
        <button
          type="button"
          onClick={() => this.setState((s) => ({ error: null, attempt: s.attempt + 1 }))}
          className="mt-3 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          {copy.reload}
        </button>
      </section>
    )
  }
}
