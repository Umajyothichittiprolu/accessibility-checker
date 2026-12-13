import { catchError, map, of, OperatorFunction, startWith } from 'rxjs';

import { ApiError, errorMessage } from './api-error';

/** Every screen that loads data is in exactly one of these states. */
export type LoadState<T> =
  | { status: 'loading' }
  | { status: 'error'; message: string; notFound: boolean }
  | { status: 'ready'; value: T };

export const LOADING: LoadState<never> = { status: 'loading' };

/** Turns a request into loading first, then ready or error. */
export function toLoadState<T>(): OperatorFunction<T, LoadState<T>> {
  return (source) =>
    source.pipe(
      map((value): LoadState<T> => ({ status: 'ready', value })),
      startWith(LOADING),
      catchError((error: unknown) =>
        of<LoadState<T>>({
          status: 'error',
          message: errorMessage(error),
          notFound: error instanceof ApiError && error.status === 404,
        }),
      ),
    );
}
