export type PageId = 'report' | 'track' | 'dashboard' | 'report_detail';

export interface RouteMatch {
  pathname: string;
  query: string;
  page: PageId;
  param: string | null;
}

export function isOfficerPage(page: PageId): boolean {
  return page === 'dashboard' || page === 'report_detail';
}

function parseLocation(pathname: string, search = ''): RouteMatch {
  const normalized = pathname === '/' ? '/' : pathname.replace(/\/+$/, '');
  if (normalized === '/' || normalized === '') {
    return { pathname: '/', query: search, page: 'report', param: null };
  }
  if (normalized === '/lacak') {
    return { pathname: '/lacak', query: search, page: 'track', param: null };
  }
  if (normalized.startsWith('/lacak/')) {
    const code = decodeURIComponent(normalized.slice('/lacak/'.length));
    return { pathname: normalized, query: search, page: 'track', param: code || null };
  }
  if (normalized === '/dashboard') {
    return { pathname: '/dashboard', query: search, page: 'dashboard', param: null };
  }
  const detailMatch = normalized.match(/^\/dashboard\/laporan\/(\d+)$/);
  if (detailMatch) {
    return {
      pathname: normalized,
      query: search,
      page: 'report_detail',
      param: detailMatch[1],
    };
  }
  if (normalized.startsWith('/dashboard/')) {
    return { pathname: normalized, query: search, page: 'dashboard', param: null };
  }
  return { pathname: normalized, query: search, page: 'report', param: null };
}

class RouterStore {
  current = $state<RouteMatch>(
    typeof window !== 'undefined'
      ? parseLocation(window.location.pathname, window.location.search)
      : { pathname: '/', query: '', page: 'report', param: null },
  );

  constructor() {
    if (typeof window !== 'undefined') {
      window.addEventListener('popstate', () => {
        this.current = parseLocation(window.location.pathname, window.location.search);
      });
    }
  }

  navigate(path: string): void {
    if (typeof window === 'undefined') return;
    const qIndex = path.indexOf('?');
    const nextPathname = qIndex >= 0 ? path.slice(0, qIndex) || '/' : path;
    const nextSearch = qIndex >= 0 ? path.slice(qIndex) : '';

    if (window.location.pathname + window.location.search !== path) {
      window.history.pushState({}, '', path);
    }
    this.current = parseLocation(nextPathname, nextSearch);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
}

export const router = new RouterStore();
