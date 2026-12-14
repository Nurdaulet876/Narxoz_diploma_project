import { api } from './client'
import type {
  Activity, ActivityInput, AdminDashboard, AuditRow, Course, CourseDetail, EnrollmentDetail, ImportJob, ImportResult,
  ModelInfo, Note, Notification, Page, Prediction, StudentCourse, StudentRow, TeacherDashboard, Token, User, UserAdmin,
  WhatIfInput, WhatIfResult,
} from './types'

const qs = (p: Record<string, string | number | undefined | null>) => {
  const s = new URLSearchParams()
  for (const [k, v] of Object.entries(p)) if (v !== undefined && v !== null && v !== '') s.set(k, String(v))
  const str = s.toString()
  return str ? `?${str}` : ''
}

export type CourseInput = { code: string; title: string; lms: string; term: string; teacher_id?: number | null }
export type NoteInput = { kind: string; status: string; text: string }
export type UserInput = { full_name: string; email: string; role: string; password?: string }

export const Auth = {
  login: (email: string, password: string) => api<Token>('/auth/login', { body: { email, password } }),
  register: (full_name: string, email: string, password: string) => api<Token>('/auth/register', { body: { full_name, email, password } }),
  logout: () => api<void>('/auth/logout', { method: 'POST' }),
  me: () => api<User>('/auth/me'),
  updateMe: (full_name: string) => api<User>('/auth/me', { method: 'PATCH', body: { full_name } }),
  changePassword: (old_password: string, new_password: string) => api<void>('/auth/me/password', { body: { old_password, new_password } }),
}

export const Courses = {
  list: (p: { search?: string; lms?: string; sort?: string; page?: number; size?: number }) => api<Page<Course>>(`/courses${qs(p)}`),
  get: (id: number) => api<CourseDetail>(`/courses/${id}`),
  create: (d: CourseInput) => api<Course>('/courses', { body: d }),
  update: (id: number, d: CourseInput) => api<Course>(`/courses/${id}`, { method: 'PUT', body: d }),
  remove: (id: number) => api<void>(`/courses/${id}`, { method: 'DELETE' }),
  students: (id: number, p: { search?: string; risk?: string; sort?: string; page?: number }) => api<Page<StudentRow>>(`/courses/${id}/students${qs(p)}`),
  enroll: (id: number, email: string, full_name?: string) => api<{ enrollment_id: number }>(`/courses/${id}/students`, { body: { email, full_name: full_name || null } }),
  importCsv: (id: number, file: File) => { const f = new FormData(); f.append('file', file); return api<ImportResult>(`/courses/${id}/import`, { form: f }) },
  recalculate: (id: number) => api<{ updated: number; new_high_risk: number }>(`/courses/${id}/recalculate`, { method: 'POST' }),
  exportCsv: (id: number) => api<string>(`/courses/${id}/export`, { raw: true }),
}

export const Enrollments = {
  get: (id: number) => api<EnrollmentDetail>(`/enrollments/${id}`),
  remove: (id: number) => api<void>(`/enrollments/${id}`, { method: 'DELETE' }),
  predict: (id: number) => api<Prediction | null>(`/enrollments/${id}/predict`, { method: 'POST' }),
  whatIf: (id: number, d: WhatIfInput) => api<WhatIfResult>(`/enrollments/${id}/what-if`, { body: d }),
  addActivity: (id: number, d: ActivityInput) => api<Activity>(`/enrollments/${id}/activity`, { body: d }),
  updateActivity: (aid: number, d: ActivityInput) => api<Activity>(`/activity/${aid}`, { method: 'PUT', body: d }),
  removeActivity: (aid: number) => api<void>(`/activity/${aid}`, { method: 'DELETE' }),
  addNote: (id: number, d: NoteInput) => api<Note>(`/enrollments/${id}/notes`, { body: d }),
  updateNote: (nid: number, d: NoteInput) => api<Note>(`/notes/${nid}`, { method: 'PUT', body: d }),
  removeNote: (nid: number) => api<void>(`/notes/${nid}`, { method: 'DELETE' }),
  mine: () => api<StudentCourse[]>('/me/courses'),
}

export const Dash = {
  teacher: () => api<TeacherDashboard>('/dashboard/teacher'),
  admin: () => api<AdminDashboard>('/dashboard/admin'),
  notifications: () => api<Notification[]>('/notifications'),
  unread: () => api<{ count: number }>('/notifications/unread-count'),
  read: (id: number) => api<void>(`/notifications/${id}/read`, { method: 'POST' }),
  readAll: () => api<void>('/notifications/read-all', { method: 'POST' }),
}

export const Admin = {
  users: (p: { search?: string; role?: string; page?: number }) => api<Page<UserAdmin>>(`/admin/users${qs(p)}`),
  teachers: () => api<User[]>('/admin/teachers'),
  createUser: (d: UserInput) => api<User>('/admin/users', { body: d }),
  updateUser: (id: number, d: UserInput) => api<User>(`/admin/users/${id}`, { method: 'PUT', body: d }),
  toggleUser: (id: number) => api<User>(`/admin/users/${id}/toggle-active`, { method: 'POST' }),
  removeUser: (id: number) => api<void>(`/admin/users/${id}`, { method: 'DELETE' }),
  imports: () => api<ImportJob[]>('/admin/imports'),
  audit: (p: { search?: string; page?: number }) => api<Page<AuditRow>>(`/admin/audit${qs(p)}`),
  model: () => api<ModelInfo>('/admin/model'),
  reloadModel: () => api<{ version: string; predictions_updated: number }>('/admin/model/reload', { method: 'POST' }),
}
