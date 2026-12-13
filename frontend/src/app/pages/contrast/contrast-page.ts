import { ChangeDetectionStrategy, Component } from '@angular/core';

@Component({
  selector: 'app-contrast-page',
  template: `<h1>Contrast tool</h1>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ContrastPage {}
