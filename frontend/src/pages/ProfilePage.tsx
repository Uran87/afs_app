import { useEffect, useState, type FormEvent } from 'react'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import { AircraftManager } from '../components/AircraftManager'
import { OperatorManager } from '../components/OperatorManager'

function errorText(error: unknown, fallback: string) {
  return error instanceof ApiError ? error.detail : fallback
}

export function ProfilePage() {
  const { user, refresh } = useAuth()

  const [fullName, setFullName] = useState(user?.full_name ?? '')
  const [email, setEmail] = useState(user?.email ?? '')
  const [phone, setPhone] = useState(user?.phone ?? '')
  const [profileError, setProfileError] = useState('')
  const [profileSaved, setProfileSaved] = useState(false)
  const [savingProfile, setSavingProfile] = useState(false)

  const [passwordOpen, setPasswordOpen] = useState(false)
  const [oldPassword, setOldPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [passwordError, setPasswordError] = useState('')
  const [passwordSaved, setPasswordSaved] = useState(false)
  const [savingPassword, setSavingPassword] = useState(false)

  useEffect(() => {
    setFullName(user?.full_name ?? '')
    setEmail(user?.email ?? '')
    setPhone(user?.phone ?? '')
  }, [user])

  useEffect(() => {
    const target = window.location.hash.replace('#', '')
    if (!target) return
    document
      .getElementById(target)
      ?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [user])

  useEffect(() => {
    if (!passwordOpen) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !savingPassword) closePasswordModal()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [passwordOpen, savingPassword])

  if (!user) return null

  const profileChanged =
    fullName !== (user.full_name ?? '') ||
    email !== (user.email ?? '') ||
    phone !== (user.phone ?? '')

  const openPasswordModal = () => {
    setOldPassword('')
    setNewPassword('')
    setConfirmPassword('')
    setPasswordError('')
    setPasswordSaved(false)
    setPasswordOpen(true)
  }

  function closePasswordModal() {
    setPasswordOpen(false)
    setOldPassword('')
    setNewPassword('')
    setConfirmPassword('')
    setPasswordError('')
  }

  const saveProfile = async (event: FormEvent) => {
    event.preventDefault()
    setProfileError('')
    setProfileSaved(false)
    setSavingProfile(true)
    try {
      await api.updateProfile({
        full_name: fullName.trim(),
        email: email.trim(),
        phone: phone.trim(),
      })
      await refresh()
      setProfileSaved(true)
    } catch (error) {
      setProfileError(
        errorText(error, 'Не удалось сохранить данные. Проверьте соединение.'),
      )
    } finally {
      setSavingProfile(false)
    }
  }

  const savePassword = async (event: FormEvent) => {
    event.preventDefault()
    setPasswordError('')
    if (newPassword.length < 8) {
      setPasswordError('Новый пароль должен содержать не менее 8 символов.')
      return
    }
    if (newPassword !== confirmPassword) {
      setPasswordError('Новый пароль и подтверждение не совпадают.')
      return
    }
    setSavingPassword(true)
    try {
      await api.changePassword(oldPassword, newPassword)
      await refresh()
      setPasswordOpen(false)
      setOldPassword('')
      setNewPassword('')
      setConfirmPassword('')
      setPasswordSaved(true)
    } catch (error) {
      setPasswordError(
        errorText(error, 'Не удалось изменить пароль. Проверьте соединение.'),
      )
    } finally {
      setSavingPassword(false)
    }
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Личный кабинет</h1>
          <p className="muted">
            Ваши контактные данные и доступ к платформе. Логин, роль и организацию
            изменяет администратор.
          </p>
        </div>
      </div>

      {(!user.email || !user.phone) && (
        <div className="alert alert-warn">
          Заполните e-mail и номер телефона — они используются при подаче
          заявок.
        </div>
      )}

      {user.must_change_password && (
        <div className="alert alert-warn">
          Пароль был выдан администратором. Рекомендуем сменить его кнопкой
          «Сменить пароль».
        </div>
      )}

      {passwordSaved && (
        <div className="alert alert-success">Пароль изменён.</div>
      )}

      <section className="panel profile-main">
        <div className="panel-head">
          <h2>Личные данные</h2>
        </div>
          <form className="stack" onSubmit={saveProfile}>
            <div className="grid-2">
              <label className="field">
                <span>Логин</span>
                <input value={user.username} readOnly className="input-readonly" />
              </label>
              <label className="field">
                <span>Роль</span>
                <input value={user.role_display} readOnly className="input-readonly" />
              </label>
            </div>
            <label className="field">
              <span>Организация</span>
              <input
                value={user.organization_name || 'Не указана'}
                readOnly
                className="input-readonly"
              />
            </label>
            <label className="field">
              <span>ФИО</span>
              <input
                value={fullName}
                onChange={(event) => setFullName(event.target.value)}
                maxLength={255}
                placeholder="Фамилия Имя Отчество"
              />
            </label>
            <div className="grid-2">
              <label className="field">
                <span>Email</span>
                <input
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="name@example.by"
                  required
                />
              </label>
              <label className="field">
                <span>Телефон</span>
                <input
                  type="tel"
                  value={phone}
                  onChange={(event) => setPhone(event.target.value)}
                  maxLength={50}
                  placeholder="+375 (29) 123-45-67"
                  required
                />
              </label>
            </div>

            {profileError && <div className="alert alert-error">{profileError}</div>}
            {profileSaved && (
              <div className="alert alert-success">Данные сохранены.</div>
            )}

            {(profileChanged || savingProfile) && (
              <div className="form-actions">
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={savingProfile}
                >
                  {savingProfile ? 'Сохранение…' : 'Сохранить данные'}
                </button>
              </div>
            )}
          </form>

          <div className="profile-section">
            <div className="profile-section-head">
              <h3>Безопасность</h3>
            </div>
            <div className="stack">
              <p className="muted small">
                Пароль должен содержать не менее 8 символов. После смены пароля
                текущая сессия сохраняется.
              </p>
              <div className="form-actions">
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={openPasswordModal}
                >
                  Сменить пароль
                </button>
              </div>
            </div>
          </div>

          {user.role === 'applicant' && (
            <>
              <div className="profile-section" id="operators">
                <div className="profile-section-head">
                  <h3>Операторы БЛА</h3>
                </div>
                <OperatorManager />
              </div>

              <div className="profile-section" id="aircraft">
                <div className="profile-section-head">
                  <h3>БЛА — Авиапарк</h3>
                </div>
                <AircraftManager />
              </div>
            </>
          )}
      </section>

      {passwordOpen && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !savingPassword) {
              closePasswordModal()
            }
          }}
        >
          <div
            className="modal-card"
            role="dialog"
            aria-modal="true"
            aria-labelledby="password-modal-title"
          >
            <h2 id="password-modal-title">Смена пароля</h2>
            <p className="muted small">
              Введите текущий пароль и новый пароль не короче 8 символов.
            </p>
            <form className="stack" onSubmit={savePassword}>
              <label className="field">
                <span>Текущий пароль</span>
                <input
                  type="password"
                  value={oldPassword}
                  onChange={(event) => setOldPassword(event.target.value)}
                  autoComplete="current-password"
                  autoFocus
                  required
                />
              </label>
              <label className="field">
                <span>Новый пароль</span>
                <input
                  type="password"
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                  autoComplete="new-password"
                  minLength={8}
                  required
                />
              </label>
              <label className="field">
                <span>Повторите новый пароль</span>
                <input
                  type="password"
                  value={confirmPassword}
                  onChange={(event) => setConfirmPassword(event.target.value)}
                  autoComplete="new-password"
                  minLength={8}
                  required
                />
              </label>

              {passwordError && <div className="alert alert-error">{passwordError}</div>}

              <div className="modal-actions">
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={closePasswordModal}
                  disabled={savingPassword}
                >
                  Отмена
                </button>
                <button type="submit" className="btn btn-primary" disabled={savingPassword}>
                  {savingPassword ? 'Изменение…' : 'Сменить пароль'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
