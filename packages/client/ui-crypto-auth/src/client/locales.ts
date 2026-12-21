/** Eight-locale copy for the Crypto authentication account menu. */

/** Typed locale keys for the Crypto authentication menu. */
export const en = {
  trigger: 'API account', open: 'API account', close: 'Close', loading: 'Loading account…',
  signedInAs: 'Signed in as {name}', account: 'Account', credential: 'Model access',
  gateway: 'Gateway', expires: 'Credential expires', quota: 'Quota', mode: 'Sign-in mode',
  ready: 'Ready', expired: 'Expired', rejected: 'Rejected', missing: 'Missing',
  available: 'Available', low: 'Low', exhausted: 'Exhausted', unknown: 'Unknown',
  refresh: 'Refresh credential', refreshing: 'Refreshing…', signOut: 'Sign out', signingOut: 'Signing out…',
  retry: 'Retry', statusFailed: 'Account status is unavailable. Retry or sign in again.',
  refreshFailed: 'The credential could not be refreshed. Check the platform and try again.',
  logoutFailed: 'Sign-out did not complete. Retry or close the page and sign in again.',
  mockBadge: 'Local mock', externalBadge: 'API platform',
} as const

/** Locale key union derived from the English dictionary. */
export type CryptoAuthKey = keyof typeof en

/** Chinese copy. */
export const zh: Record<CryptoAuthKey, string> = {
  trigger: 'API 账号', open: 'API 账号', close: '关闭', loading: '正在读取账号…',
  signedInAs: '已登录为 {name}', account: '账号', credential: '模型访问', gateway: '网关',
  expires: '凭据到期时间', quota: '额度', mode: '登录模式', ready: '可用', expired: '已过期',
  rejected: '已拒绝', missing: '缺失', available: '可用', low: '不足', exhausted: '已用尽',
  unknown: '未知', refresh: '刷新凭据', refreshing: '正在刷新…', signOut: '退出登录',
  signingOut: '正在退出…', retry: '重试', statusFailed: '无法读取账号状态，请重试或重新登录',
  refreshFailed: '凭据刷新失败，请检查平台后重试', logoutFailed: '退出登录未完成，请重试或关闭页面后重新登录',
  mockBadge: '本地模拟', externalBadge: 'API 平台',
}

/** Japanese copy. */
export const ja: Record<CryptoAuthKey, string> = {
  trigger: 'API アカウント', open: 'API アカウント', close: '閉じる', loading: 'アカウントを読み込み中…',
  signedInAs: '{name} としてサインイン', account: 'アカウント', credential: 'モデルアクセス',
  gateway: 'ゲートウェイ', expires: '認証情報の有効期限', quota: 'クォータ', mode: 'サインイン方式',
  ready: '準備完了', expired: '期限切れ', rejected: '拒否済み', missing: '未設定', available: '利用可能',
  low: '残りわずか', exhausted: '使い切り', unknown: '不明', refresh: '認証情報を更新',
  refreshing: '更新中…', signOut: 'サインアウト', signingOut: 'サインアウト中…', retry: '再試行',
  statusFailed: 'アカウント状態を取得できません。再試行するか、再度サインインしてください。',
  refreshFailed: '認証情報を更新できませんでした。プラットフォームを確認して再試行してください。',
  logoutFailed: 'サインアウトを完了できませんでした。再試行するか、ページを閉じて再度サインインしてください。',
  mockBadge: 'ローカルモック', externalBadge: 'API プラットフォーム',
}

/** Spanish copy. */
export const es: Record<CryptoAuthKey, string> = {
  trigger: 'Cuenta de API', open: 'Cuenta de API', close: 'Cerrar', loading: 'Cargando cuenta…',
  signedInAs: 'Sesión iniciada como {name}', account: 'Cuenta', credential: 'Acceso al modelo',
  gateway: 'Pasarela', expires: 'Caducidad de la credencial', quota: 'Cuota', mode: 'Modo de acceso',
  ready: 'Lista', expired: 'Caducada', rejected: 'Rechazada', missing: 'Faltante', available: 'Disponible',
  low: 'Baja', exhausted: 'Agotada', unknown: 'Desconocida', refresh: 'Actualizar credencial',
  refreshing: 'Actualizando…', signOut: 'Cerrar sesión', signingOut: 'Cerrando sesión…', retry: 'Reintentar',
  statusFailed: 'No se puede consultar la cuenta. Reintente o inicie sesión de nuevo.',
  refreshFailed: 'No se pudo actualizar la credencial. Compruebe la plataforma e inténtelo de nuevo.',
  logoutFailed: 'No se completó el cierre de sesión. Reintente o cierre la página e inicie sesión de nuevo.',
  mockBadge: 'Simulación local', externalBadge: 'Plataforma de API',
}

/** French copy. */
export const fr: Record<CryptoAuthKey, string> = {
  trigger: 'Compte API', open: 'Compte API', close: 'Fermer', loading: 'Chargement du compte…',
  signedInAs: 'Connecté en tant que {name}', account: 'Compte', credential: 'Accès au modèle',
  gateway: 'Passerelle', expires: 'Expiration de l’identifiant', quota: 'Quota', mode: 'Mode de connexion',
  ready: 'Prêt', expired: 'Expiré', rejected: 'Refusé', missing: 'Absent', available: 'Disponible',
  low: 'Faible', exhausted: 'Épuisé', unknown: 'Inconnu', refresh: 'Actualiser l’identifiant',
  refreshing: 'Actualisation…', signOut: 'Se déconnecter', signingOut: 'Déconnexion…', retry: 'Réessayer',
  statusFailed: 'L’état du compte est indisponible. Réessayez ou reconnectez-vous.',
  refreshFailed: 'L’identifiant n’a pas pu être actualisé. Vérifiez la plateforme et réessayez.',
  logoutFailed: 'La déconnexion n’est pas terminée. Réessayez ou fermez la page puis reconnectez-vous.',
  mockBadge: 'Simulation locale', externalBadge: 'Plateforme API',
}

/** German copy. */
export const de: Record<CryptoAuthKey, string> = {
  trigger: 'API-Konto', open: 'API-Konto', close: 'Schließen', loading: 'Konto wird geladen…',
  signedInAs: 'Angemeldet als {name}', account: 'Konto', credential: 'Modellzugriff',
  gateway: 'Gateway', expires: 'Ablauf der Anmeldedaten', quota: 'Kontingent', mode: 'Anmeldemodus',
  ready: 'Bereit', expired: 'Abgelaufen', rejected: 'Abgelehnt', missing: 'Fehlt', available: 'Verfügbar',
  low: 'Niedrig', exhausted: 'Aufgebraucht', unknown: 'Unbekannt', refresh: 'Anmeldedaten aktualisieren',
  refreshing: 'Wird aktualisiert…', signOut: 'Abmelden', signingOut: 'Wird abgemeldet…', retry: 'Erneut versuchen',
  statusFailed: 'Der Kontostatus ist nicht verfügbar. Versuchen Sie es erneut oder melden Sie sich erneut an.',
  refreshFailed: 'Die Anmeldedaten konnten nicht aktualisiert werden. Prüfen Sie die Plattform und versuchen Sie es erneut.',
  logoutFailed: 'Die Abmeldung wurde nicht abgeschlossen. Versuchen Sie es erneut oder schließen Sie die Seite und melden Sie sich erneut an.',
  mockBadge: 'Lokale Simulation', externalBadge: 'API-Plattform',
}

/** Russian copy. */
export const ru: Record<CryptoAuthKey, string> = {
  trigger: 'Учетная запись API', open: 'Учетная запись API', close: 'Закрыть', loading: 'Загрузка учетной записи…',
  signedInAs: 'Выполнен вход как {name}', account: 'Учетная запись', credential: 'Доступ к модели',
  gateway: 'Шлюз', expires: 'Срок действия учетных данных', quota: 'Квота', mode: 'Режим входа',
  ready: 'Готово', expired: 'Истекло', rejected: 'Отклонено', missing: 'Отсутствует', available: 'Доступно',
  low: 'Мало', exhausted: 'Исчерпано', unknown: 'Неизвестно', refresh: 'Обновить учетные данные',
  refreshing: 'Обновление…', signOut: 'Выйти', signingOut: 'Выход…', retry: 'Повторить',
  statusFailed: 'Состояние учетной записи недоступно. Повторите попытку или войдите снова.',
  refreshFailed: 'Не удалось обновить учетные данные. Проверьте платформу и повторите попытку.',
  logoutFailed: 'Выход не завершен. Повторите попытку или закройте страницу и войдите снова.',
  mockBadge: 'Локальная имитация', externalBadge: 'Платформа API',
}

/** Portuguese copy. */
export const pt: Record<CryptoAuthKey, string> = {
  trigger: 'Conta de API', open: 'Conta de API', close: 'Fechar', loading: 'Carregando conta…',
  signedInAs: 'Conectado como {name}', account: 'Conta', credential: 'Acesso ao modelo',
  gateway: 'Gateway', expires: 'Expiração da credencial', quota: 'Cota', mode: 'Modo de login',
  ready: 'Pronta', expired: 'Expirada', rejected: 'Rejeitada', missing: 'Ausente', available: 'Disponível',
  low: 'Baixa', exhausted: 'Esgotada', unknown: 'Desconhecida', refresh: 'Atualizar credencial',
  refreshing: 'Atualizando…', signOut: 'Sair', signingOut: 'Saindo…', retry: 'Tentar novamente',
  statusFailed: 'O estado da conta está indisponível. Tente novamente ou faça login de novo.',
  refreshFailed: 'Não foi possível atualizar a credencial. Verifique a plataforma e tente novamente.',
  logoutFailed: 'A saída não foi concluída. Tente novamente ou feche a página e faça login de novo.',
  mockBadge: 'Simulação local', externalBadge: 'Plataforma de API',
}
