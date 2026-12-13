import { inject, Injectable } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { RouterStateSnapshot, TitleStrategy } from '@angular/router';

const SITE = 'Access Check';

/** Adds the site name to every route title: "History | Access Check". */
@Injectable({ providedIn: 'root' })
export class PageTitle extends TitleStrategy {
  private readonly title = inject(Title);

  override updateTitle(route: RouterStateSnapshot): void {
    this.set(this.buildTitle(route));
  }

  /** For pages that know their title only after loading data. */
  set(pageTitle: string | undefined): void {
    this.title.setTitle(pageTitle ? `${pageTitle} | ${SITE}` : SITE);
  }
}
