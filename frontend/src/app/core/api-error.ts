import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { catchError, throwError } from 'rxjs';

/** Every failed request reaches the app as this error, with a message we can show. */
export class ApiError extends Error {
  constructor(
    message: string,
    /** HTTP status, or 0 when no answer came back. */
    readonly status: number,
  ) {
    super(message);
  }
}

export const apiErrorInterceptor: HttpInterceptorFn = (request, next) =>
  next(request).pipe(
    catchError((error: HttpErrorResponse) =>
      throwError(() => new ApiError(readMessage(error), error.status)),
    ),
  );

/** The text to show for any error, also for one that did not come from the API. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong. Please try again.';
}

function readMessage(response: HttpErrorResponse): string {
  // The API explains its errors in one friendly sentence: { "detail": "..." }.
  const body = response.error as { detail?: unknown } | null;
  if (typeof body?.detail === 'string') {
    return body.detail;
  }
  if (response.status === 0) {
    return 'The server cannot be reached. Check your connection and try again.';
  }
  return 'The server has a problem right now. Please try again in a moment.';
}
