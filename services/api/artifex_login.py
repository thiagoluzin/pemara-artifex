"""Render the ARTIFEX sign-in form using Maestro's issued CSRF value."""

from html import escape


ERRORS = {
    401: "Usuário ou senha inválidos.",
    403: "A página de acesso expirou. Tente entrar novamente.",
    413: "O formulário excedeu o tamanho permitido.",
    429: "Muitas tentativas. Aguarde alguns minutos e tente novamente.",
    503: "O serviço de acesso está indisponível. Tente novamente em instantes.",
}


def render_login(csrf: str, status: int) -> str:
    message = ERRORS.get(status, "Não foi possível entrar. Tente novamente.")
    feedback = (
        f'<p class="feedback" role="alert">{message}</p>' if status != 200 else ""
    )
    form = (
        f"""
        <form method="post" action="/login">
          <input type="hidden" name="csrf_token" value="{escape(csrf, quote=True)}">
          <label for="usuario">Usuário</label>
          <input id="usuario" name="usuario" autocomplete="username" placeholder="Seu usuário do Maestro" required>
          <label for="senha">Senha</label>
          <input id="senha" name="senha" type="password" autocomplete="current-password" placeholder="Sua senha" required>
          <button type="submit">Entrar no ARTIFEX</button>
        </form>
    """
        if csrf
        else '<a class="button" href="/login">Tentar novamente</a>'
    )
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Entrar no ARTIFEX</title>
  <link rel="stylesheet" href="/assets/artifex-login.css">
</head>
<body>
  <main class="card" aria-labelledby="login-heading">
    <div class="brand">
      <span class="mark" aria-hidden="true">A</span>
      <span>ARTIFEX</span>
      <span class="studio-pill">Estúdio</span>
    </div>
    <h1 id="login-heading">Entre no estúdio</h1>
    <p>O Maestro cuida do acesso ao ARTIFEX. Use o mesmo usuário e senha.</p>
    {feedback}
    {form}
    <details class="access-help"><summary>Primeiro acesso ou esqueci minha senha</summary>
      <p>Confira o usuário recebido com o acesso ao estúdio. Se você ainda não o recebeu ou precisa redefinir a senha, fale com o responsável pela sua conta do Maestro ou use o canal de suporte da compra. Nunca envie sua senha.</p>
    </details>
  </main>
</body>
</html>"""
