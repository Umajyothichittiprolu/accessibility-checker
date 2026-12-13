import { ChangeDetectionStrategy, Component } from '@angular/core';

@Component({
  selector: 'app-rules-page',
  template: `<h1>What we check</h1>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RulesPage {}
