class Login extends BB.View

  el: '#login-container'

  events:
    'submit #login-form': 'loginSubmit'

  initialize: () ->
    @login_form = $('#login-form', @$el)
    @login_button = $('#login-submit')

  loginSubmit: (e) ->
    e.preventDefault();
    if @login_button.hasClass('disabled')
      return

    @login_button.button('loading')
    form_data = BB.Form.toObject(@login_form);
    BB.Transport.ajaxRequest '/auth',
      data: form_data
      success: (data) =>
        if !data.error
          # форк: вход идёт через XHR — явно отдаём логин и пароль менеджеру паролей браузера
          gone = false
          go = -> if !gone then gone = true; window.location = data.url
          setTimeout(go, 1500)
          try
            if window.PasswordCredential && navigator.credentials && navigator.credentials.store
              return navigator.credentials.store(new PasswordCredential(@login_form[0])).then(go, go)
          catch err
          go()

      error: (response) =>
        data = response.responseJSON || {}
        if data.error
          BB.Form.renderErrorOutput(@login_form, data.message, data.errors)
        @login_button.button('reset')
        @render()