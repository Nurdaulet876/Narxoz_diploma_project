import { activitySchema, courseSchema, loginSchema, registerSchema } from '../lib/validation'

describe('клиентская валидация', () => {
  it('нормализует email при входе', () => {
    expect(loginSchema.parse({ email: ' User@Edu.KZ ', password: 'x' }).email).toBe('user@edu.kz')
  })
  it('требует совпадения паролей при регистрации', () => {
    const r = registerSchema.safeParse({ full_name: 'Иван', email: 'i@x.kz', password: 'abc12345', password2: 'abc12346' })
    expect(r.success).toBe(false)
    expect(r.error?.issues[0].path).toEqual(['password2'])
  })
  it('отклоняет слабый пароль', () => {
    expect(registerSchema.safeParse({ full_name: 'Иван', email: 'i@x.kz', password: 'password', password2: 'password' }).success).toBe(false)
  })
  it('проверяет формат кода курса и переводит в верхний регистр', () => {
    expect(courseSchema.parse({ code: 'aaa-2014j', title: 'Курс', lms: 'Moodle', term: '2026 осень' }).code).toBe('AAA-2014J')
    expect(courseSchema.safeParse({ code: 'AAA2014', title: 'Курс', lms: 'Moodle', term: '2026 осень' }).success).toBe(false)
  })
  it('пустой балл превращается в null, а late > submitted — ошибка', () => {
    const base = { week: '3', clicks: '40', active_days: '3', forum_clicks: '0', quiz_clicks: '0', submitted: '1', late: '0', missed: '0', score: '' }
    expect(activitySchema.parse(base).score).toBeNull()
    expect(activitySchema.safeParse({ ...base, late: '2' }).success).toBe(false)
    expect(activitySchema.safeParse({ ...base, active_days: '9' }).success).toBe(false)
  })
})
