export type Role = 'admin' | 'teacher' | 'student'
export type RiskLevel = 'low' | 'medium' | 'high' | 'none'

export interface User { id: number; email: string; full_name: string; role: Role; is_active: boolean; created_at: string }
export interface UserAdmin extends User { links: number }
export interface Token { access_token: string; user: User }
export interface Page<T> { items: T[]; total: number; page: number; pages: number; size: number }

export interface RiskStats { n: number; high: number; medium: number; low: number; none: number }
export interface Course { id: number; code: string; title: string; lms: string; term: string; teacher_id: number; teacher_name: string; stats: RiskStats }
export interface CourseDetail extends Course { weekly_avg_clicks: (number | null)[]; max_week: number }

export interface StudentRow {
  enrollment_id: number; student_id: number; full_name: string; email: string
  probability: number | null; risk_level: RiskLevel; avg_score: number | null; avg_clicks: number | null; days_since_last: number | null
}

export interface Activity {
  id: number; enrollment_id: number; week: number; clicks: number; active_days: number; forum_clicks: number; quiz_clicks: number
  submitted: number; late: number; missed: number; score: number | null
}
export type ActivityInput = Omit<Activity, 'id' | 'enrollment_id'>

export interface Factor { feature: string; value: number; mean: number; contribution: number }
export interface Prediction { id: number; week: number; probability: number; risk_level: Exclude<RiskLevel, 'none'>; model_version: string; factors: Factor[]; created_at: string }

export interface Note { id: number; enrollment_id: number; kind: string; status: string; text: string; author_name: string | null; created_at: string }

export interface EnrollmentDetail {
  enrollment_id: number; enrolled_at: string; student: User; course: Course; activities: Activity[]
  features: Record<string, number> | null; prediction: Prediction | null; history: Prediction[]
  weekly_avg_clicks: (number | null)[]; notes: Note[]; model_ready: boolean
}
export interface StudentCourse {
  enrollment_id: number; course: Course; activities: Activity[]; features: Record<string, number> | null
  prediction: Prediction | null; weekly_avg_clicks: (number | null)[]
}

export interface WhatIfInput { extra_clicks: number; submit_missed: number; score_boost: number; back_to_study: boolean }
export interface WhatIfResult { current: number; simulated: number; current_level: RiskLevel; simulated_level: RiskLevel }

export interface ImportResult {
  rows_ok: number; rows_failed: number; errors: string[]; students_updated: number; students_created: number
  predictions_updated: number; new_high_risk: number; model_ready: boolean
}

export interface Notification { id: number; enrollment_id: number | null; text: string; is_read: boolean; created_at: string }
export interface AttentionRow { enrollment_id: number; full_name: string; course_code: string; probability: number; risk_level: RiskLevel }
export interface TeacherDashboard {
  total: number; stats: RiskStats; avg_score: number | null; courses: Course[]; attention: AttentionRow[]
  notifications: Notification[]; model_ready: boolean
}
export interface AuditRow { id: number; user_name: string; action: string; detail: string; created_at: string }
export interface AdminDashboard {
  users: number; teachers: number; students: number; blocked: number; courses: number; predictions: number
  stats: RiskStats; model_ready: boolean; model_version: string | null; recent_audit: AuditRow[]
}
export interface ImportJob { id: number; course_code: string; user_name: string; file_name: string; rows_ok: number; rows_failed: number; status: string; created_at: string }

export interface ModelMetrics {
  accuracy?: number; precision?: number; recall?: number; f1?: number; roc_auc?: number
  confusion_matrix?: number[][]; n_train?: number; n_test?: number
  accuracy_by_week?: Record<string, number>; feature_importances?: Record<string, number>
}
export interface ModelVersion { id: number; version: string; algorithm: string; metrics: ModelMetrics; is_active: boolean; loaded_at: string }
export interface ModelInfo {
  ready: boolean; message: string; feature_names: string[]; versions: ModelVersion[]
  meta: { version: string; algorithm: string; trained_at?: string; dataset?: string; target?: string; metrics?: ModelMetrics } | null
}
