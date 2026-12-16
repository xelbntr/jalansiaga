export interface RouteMatch {
  pathname: string;
  page: 'report' | 'track' | 'testlab' | 'dashboard';
  param: string | null;
}

function parseLocation(pathname: string): RouteMatch {
  const normalized = pathname === '/' ? '/' : pathname.replace(/\/+$/, '');
  if (normalized === '/' || normalized === '') {
    return { pathname: '/', page: 'report', param: null };
  }
  if (normalized === '/lacak') {
    return { pathname: '/lacak', page: 'track', param: null };
  }
  if (normalized.startsWith('/lacak/')) {
    const code = decodeURIComponent(normalized.slice('/lacak/'.length));
    return { pathname: normalized, page: 'track', param: code || null };
  }
  if (normalized === '/uji') {
    return { pathname: '/uji', page: 'testlab', param: null };
  }
  if (normalized === '/dashboard' || normalized.startsWith('/dashboard/')) {
    return { pathname: normalized, page: 'dashboard', param: normalized };
  }
  return { pathname: normalized, page: 'report', param: null };
}

class RouterStore {
  current = $state<RouteMatch>(
    typeof window !== 'undefined'
      ? parseLocation(window.location.pathname)
      : { pathname: '/', page: 'report', param: null },
  );

  constructor() {
    if (typeof window !== 'undefined') {
      window.addEventListener('popstate', () => {
        this.current = parseLocation(window.location.pathname);
      });
    }
  }

  navigate(path: string): void {
    if (typeof window === 'undefined') return;
    if (window.location.pathname !== path) {
      window.history.pushState({}, '', path);
    }
    this.current = parseLocation(path);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
}

export const router = new RouterStore();
