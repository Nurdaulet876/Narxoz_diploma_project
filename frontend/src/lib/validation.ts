import { z } from 'zod'

// Клиентская валидация (те же правила проверяет сервер в app/schemas).
export const email = z.string().trim().toLowerCase().regex(/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/, 'Введите корректный email')
export const name = z.string().trim().min(2, 'Имя: от 2 до 60 символов').max(60, 'Имя: от 2 до 60 символов')
export const password = z.string()
  .min(8, 'Минимум 8 символов').max(72, 'Максимум 72 символа')
  .regex(/\d/, 'Нужна хотя бы одна цифра').regex(/[^\d\s]/, 'Нужны буквы')

const int = (lo: number, hi: number) =>
  z.coerce.number({ invalid_type_error: `Целое число от ${lo} до ${hi}` }).int(`Целое число от ${lo} до ${hi}`)
    .min(lo, `Целое число от ${lo} до ${hi}`).max(hi, `Целое число от ${lo} до ${hi}`)

export const loginSchema = z.object({ email, password: z.string().min(1, 'Введите пароль') })

export const registerSchema = z.object({ full_name: name, email, password, password2: z.string() })
  .refine((d) => d.password === d.password2, { path: ['password2'], message: 'Пароли не совпадают' })

export const courseSchema = z.object({
  code: z.string().trim().toUpperCase().regex(/^[A-Z]{3}-\d{4}[BJ]$/, 'Формат: AAA-2014J (3 заглавные буквы, год, B или J)'),
  title: z.string().trim().min(3, 'Название: от 3 до 80 символов').max(80, 'Название: от 3 до 80 символов'),
  lms: z.enum(['Moodle', 'Canvas']),
  term: z.string().min(1, 'Выберите семестр'),
  teacher_id: z.string().optional(),
})

export const activitySchema = z.object({
  week: int(1, 20), clicks: int(0, 5000), active_days: int(0, 7), forum_clicks: int(0, 2000), quiz_clicks: int(0, 2000),
  submitted: int(0, 5), late: int(0, 5), missed: int(0, 5),
  score: z.union([z.literal(''), int(0, 100)]).transform((v) => (v === '' ? null : v)),
}).refine((d) => d.late <= d.submitted, { path: ['late'], message: 'Не может быть больше, чем сдано' })

export const noteSchema = z.object({
  kind: z.enum(['email', 'call', 'consultation', 'extra_task']),
  status: z.enum(['planned', 'done', 'cancelled']),
  text: z.string().trim().min(5, 'Текст: от 5 до 500 символов').max(500, 'Текст: от 5 до 500 символов'),
})

export const enrollSchema = z.object({ email, full_name: z.string().trim().max(60).optional() })

export const userSchema = (isNew: boolean) => z.object({
  full_name: name, email, role: z.enum(['admin', 'teacher', 'student']),
  password: isNew ? password : z.string().optional(),
})

export const profileSchema = z.object({ full_name: name })
export const passwordSchema = z.object({ old_password: z.string().min(1, 'Введите текущий пароль'), new_password: password, new_password2: z.string() })
  .refine((d) => d.new_password === d.new_password2, { path: ['new_password2'], message: 'Пароли не совпадают' })
