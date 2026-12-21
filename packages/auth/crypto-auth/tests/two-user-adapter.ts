/** Deterministic external adapter with distinct Alice and Bob identities and credentials. */
import type {
  CryptoAdapterSession,
  CryptoAuthAdapter,
  CryptoExternalAdapterConfig,
  CryptoPlatformCredential,
  CryptoSignInAction,
  CryptoSignInCompletionRequest,
  CryptoSignInResult,
  CryptoSignInStartRequest,
} from '../src/types.ts'

/** External adapter fixture used by credential-isolation and model-provider tests. */
export class TwoUserAdapter implements CryptoAuthAdapter {
  readonly id = 'two-user'
  readonly refreshed: string[] = []
  readonly loggedOut: string[] = []
  private signIns = 0
  private refreshes = 0

  /**
   * @param baseUrlForSubject - optional gateway URL lookup for each signed-in subject.
   */
  constructor(
    private readonly baseUrlForSubject: (subject: string) => string =
      subject => `https://platform.example/${subject}`,
  ) {}

  configure(_config: CryptoExternalAdapterConfig): void {}

  startSignIn(request: CryptoSignInStartRequest): Promise<CryptoSignInAction> {
    const query = new URLSearchParams({ state: request.state, code: request.nonce })
    return Promise.resolve({ kind: 'redirect', redirectUrl: `${request.redirectUri}?${query.toString()}` })
  }

  completeSignIn(_request: CryptoSignInCompletionRequest): Promise<CryptoSignInResult> {
    const subject = this.signIns++ % 2 === 0 ? 'alice' : 'bob'
    return Promise.resolve({
      identity: { subject, displayName: subject === 'alice' ? 'Alice' : 'Bob' },
      claims: { lineage: subject },
    })
  }

  verifySession(_session: CryptoAdapterSession): Promise<boolean> {
    return Promise.resolve(true)
  }

  logout(session: CryptoAdapterSession): Promise<void> {
    this.loggedOut.push(session.identity.subject)
    return Promise.resolve()
  }

  fetchCredential(session: CryptoAdapterSession): Promise<CryptoPlatformCredential> {
    return Promise.resolve(this.credential(session.identity.subject, 'key', session.identity.subject, 3_600_000))
  }

  refreshCredential(session: CryptoAdapterSession): Promise<CryptoPlatformCredential> {
    this.refreshed.push(session.identity.subject)
    return Promise.resolve(this.credential(
      session.identity.subject,
      `refreshed-${++this.refreshes}`,
      session.identity.subject,
      3_600_000,
    ))
  }

  /**
   * @param subject - provider subject.
   * @param prefix - API-key prefix.
   * @param basePath - path below `https://platform.example`.
   * @param lifetimeMs - credential lifetime.
   * @returns one complete mock platform credential.
   */
  credential(
    subject: string,
    prefix: string,
    basePath: string,
    lifetimeMs: number,
  ): CryptoPlatformCredential {
    return {
      baseUrl: this.baseUrlForSubject(basePath),
      apiKey: `${prefix}-${subject}`,
      expiresAt: Date.now() + lifetimeMs,
      quota: { status: 'available', unit: 'tokens' },
    }
  }
}
