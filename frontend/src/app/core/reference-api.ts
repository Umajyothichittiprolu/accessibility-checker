import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { ContrastResult, Rule } from './models';

/** The parts of the API that do not belong to one scan. */
@Injectable({ providedIn: 'root' })
export class ReferenceApi {
  private readonly http = inject(HttpClient);

  rules(): Observable<Rule[]> {
    return this.http.get<Rule[]>('/api/rules');
  }

  contrast(foreground: string, background: string): Observable<ContrastResult> {
    return this.http.get<ContrastResult>('/api/contrast', { params: { foreground, background } });
  }
}
