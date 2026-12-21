/** Typed sign-in page copy for every shipped Web locale. */

/** Locale keys supported by the browser sign-in document. */
export type CryptoAuthLocale = 'en' | 'zh' | 'ja' | 'es' | 'fr' | 'de' | 'ru' | 'pt'

/** Copy used by the anonymous Crypto Harness sign-in page. */
export interface CryptoAuthPageCopy {
  readonly title: string
  readonly description: string
  readonly mockDescription: string
  readonly action: string
  readonly retry: string
  readonly invalid: string
  readonly failed: string
}

/** Sign-in page copy indexed by the language selected from `Accept-Language`. */
export const cryptoAuthPageCopy: Readonly<Record<CryptoAuthLocale, CryptoAuthPageCopy>> = {
  en: {
    title: 'Sign in to Crypto Harness',
    description: 'Use your API management account. Crypto Harness retrieves model access after sign-in.',
    mockDescription: 'Local mock mode exercises sign-in and model credentials without contacting an external platform.',
    action: 'Continue to sign in',
    retry: 'Return to sign-in',
    invalid: 'This sign-in response expired or was already used. Start again.',
    failed: 'Sign-in did not complete. Check the platform connection and try again.',
  },
  zh: {
    title: '登录 Crypto Harness',
    description: '使用 API 管理平台账号。登录后，Crypto Harness 会自动获取模型访问凭据。',
    mockDescription: '本地模拟模式不会连接外部平台，可用于验证登录与模型凭据流程。',
    action: '继续登录',
    retry: '返回登录',
    invalid: '此登录响应已过期或已被使用，请重新开始',
    failed: '登录未完成，请检查平台连接后重试',
  },
  ja: {
    title: 'Crypto Harness にサインイン',
    description: 'API 管理アカウントを使用します。サインイン後、モデルアクセスの認証情報を取得します。',
    mockDescription: 'ローカルモックモードは外部プラットフォームに接続せず、サインインとモデル認証情報の流れを確認します。',
    action: 'サインインを続ける',
    retry: 'サインインに戻る',
    invalid: 'このサインイン応答は期限切れか使用済みです。もう一度開始してください。',
    failed: 'サインインを完了できませんでした。プラットフォーム接続を確認して再試行してください。',
  },
  es: {
    title: 'Iniciar sesión en Crypto Harness',
    description: 'Use su cuenta de gestión de API. Crypto Harness obtiene el acceso al modelo después del inicio de sesión.',
    mockDescription: 'El modo simulado local prueba el inicio de sesión y las credenciales sin contactar una plataforma externa.',
    action: 'Continuar al inicio de sesión',
    retry: 'Volver al inicio de sesión',
    invalid: 'Esta respuesta de inicio de sesión caducó o ya se usó. Empiece de nuevo.',
    failed: 'No se completó el inicio de sesión. Compruebe la conexión con la plataforma e inténtelo de nuevo.',
  },
  fr: {
    title: 'Se connecter à Crypto Harness',
    description: 'Utilisez votre compte de gestion des API. Crypto Harness récupère l’accès au modèle après la connexion.',
    mockDescription: 'Le mode simulé local valide la connexion et les identifiants sans contacter une plateforme externe.',
    action: 'Continuer vers la connexion',
    retry: 'Revenir à la connexion',
    invalid: 'Cette réponse de connexion a expiré ou a déjà été utilisée. Recommencez.',
    failed: 'La connexion n’est pas terminée. Vérifiez la connexion à la plateforme et réessayez.',
  },
  de: {
    title: 'Bei Crypto Harness anmelden',
    description: 'Verwenden Sie Ihr API-Verwaltungskonto. Crypto Harness ruft nach der Anmeldung den Modellzugriff ab.',
    mockDescription: 'Der lokale Mock-Modus prüft Anmeldung und Modellanmeldedaten ohne Verbindung zu einer externen Plattform.',
    action: 'Anmeldung fortsetzen',
    retry: 'Zurück zur Anmeldung',
    invalid: 'Diese Anmeldeantwort ist abgelaufen oder wurde bereits verwendet. Beginnen Sie erneut.',
    failed: 'Die Anmeldung wurde nicht abgeschlossen. Prüfen Sie die Plattformverbindung und versuchen Sie es erneut.',
  },
  ru: {
    title: 'Вход в Crypto Harness',
    description: 'Используйте учетную запись управления API. После входа Crypto Harness получит доступ к моделям.',
    mockDescription: 'Локальный тестовый режим проверяет вход и учетные данные без обращения к внешней платформе.',
    action: 'Продолжить вход',
    retry: 'Вернуться ко входу',
    invalid: 'Срок ответа на вход истек или он уже использован. Начните заново.',
    failed: 'Вход не завершен. Проверьте подключение к платформе и повторите попытку.',
  },
  pt: {
    title: 'Entrar no Crypto Harness',
    description: 'Use sua conta de gerenciamento de API. O Crypto Harness obtém o acesso ao modelo após o login.',
    mockDescription: 'O modo simulado local testa o login e as credenciais sem contatar uma plataforma externa.',
    action: 'Continuar para entrar',
    retry: 'Voltar ao login',
    invalid: 'Esta resposta de login expirou ou já foi usada. Comece novamente.',
    failed: 'O login não foi concluído. Verifique a conexão com a plataforma e tente novamente.',
  },
}

/**
 * Select supported page copy from an HTTP Accept-Language value.
 * @param value - browser language preference header.
 * @returns a supported locale key, defaulting to English.
 */
export function selectCryptoAuthLocale(value: string | readonly string[] | undefined): CryptoAuthLocale {
  const raw = typeof value === 'string' ? value : value?.join(',') ?? ''
  for (const entry of raw.split(',')) {
    const language = entry.trim().split(/[-;]/u)[0]?.toLowerCase()
    if (language !== undefined && Object.hasOwn(cryptoAuthPageCopy, language)) return language as CryptoAuthLocale
  }
  return 'en'
}
