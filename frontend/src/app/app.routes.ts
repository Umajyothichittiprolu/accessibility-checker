import { Routes } from '@angular/router';

// Each page is its own download, loaded when somebody opens it.
export const routes: Routes = [
  {
    path: '',
    title: 'Check a web page',
    loadComponent: () => import('./pages/home/home-page').then((m) => m.HomePage),
  },
  {
    path: 'scans/:id',
    title: 'Report',
    loadComponent: () => import('./pages/report/report-page').then((m) => m.ReportPage),
  },
  {
    path: 'history',
    title: 'History',
    loadComponent: () => import('./pages/history/history-page').then((m) => m.HistoryPage),
  },
  {
    path: 'contrast',
    title: 'Contrast tool',
    loadComponent: () => import('./pages/contrast/contrast-page').then((m) => m.ContrastPage),
  },
  {
    path: 'rules',
    title: 'What we check',
    loadComponent: () => import('./pages/rules/rules-page').then((m) => m.RulesPage),
  },
  {
    path: '**',
    title: 'Page not found',
    loadComponent: () => import('./pages/not-found/not-found-page').then((m) => m.NotFoundPage),
  },
];
