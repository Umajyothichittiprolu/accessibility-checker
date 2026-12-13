import { Injectable, signal } from '@angular/core';

/**
 * Tells screen readers about changes that are only visible otherwise.
 * The app shell shows `message` in one hidden live region that always exists,
 * because regions added together with their text are often not read out.
 */
@Injectable({ providedIn: 'root' })
export class Announcer {
  private readonly current = signal('');
  private waiting = '';
  readonly message = this.current.asReadonly();

  say(message: string): void {
    this.current.set(this.waiting + message);
    this.waiting = '';
  }

  /**
   * For a message that another one follows at once. Said on its own, it would
   * be replaced before anybody hears it.
   */
  sayWithNext(message: string): void {
    this.waiting = `${message} `;
  }
}
