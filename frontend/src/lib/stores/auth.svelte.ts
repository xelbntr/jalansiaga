export const WORKER_DEMO_PIN = '1234';

/**
 * In-memory worker authentication state.
 * Intentionally avoids localStorage/sessionStorage so login stays active
 * during SPA navigation and resets on page refresh or close/reopen.
 */
class WorkerAuthStore {
  isAuthenticated = $state(false);
  loginModalOpen = $state(false);
  redirectAfterLogin = $state<string | null>(null);

  openLogin(redirectTo: string | null = null): void {
    this.redirectAfterLogin = redirectTo;
    this.loginModalOpen = true;
  }

  closeLogin(): void {
    this.loginModalOpen = false;
    this.redirectAfterLogin = null;
  }

  verifyPin(pin: string): boolean {
    if (pin === WORKER_DEMO_PIN) {
      this.isAuthenticated = true;
      this.loginModalOpen = false;
      return true;
    }
    return false;
  }

  logout(): void {
    this.isAuthenticated = false;
  }
}

export const workerAuth = new WorkerAuthStore();
