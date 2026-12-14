import { expect, test } from '@playwright/test'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))

// Критический сценарий преподавателя: вход → курс → импорт CSV из LMS → студенты на месте → карточка студента.
// Требует базу после `python -m app.seed` (демо-аккаунт teacher@edu.kz / teach123).
test('преподаватель импортирует активность и открывает студента', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill('teacher@edu.kz')
  await page.getByLabel('Пароль').fill('teach123')
  await page.getByRole('button', { name: 'Войти' }).click()
  await expect(page.getByRole('heading', { name: 'Обзор' })).toBeVisible()

  await page.getByRole('link', { name: 'Курсы' }).click()
  await page.getByRole('link', { name: 'Основы программирования' }).click()
  await expect(page.getByRole('heading', { name: 'Студенты' })).toBeVisible()

  await page.getByRole('button', { name: 'Импорт из LMS' }).click()
  await page.getByLabel('CSV-файл, до 2 МБ').setInputFiles(path.join(here, '..', '..', 'sample-data', 'lms_export_example.csv'))
  await page.getByRole('button', { name: 'Импортировать' }).click()
  await expect(page.getByRole('heading', { name: 'Импорт завершён' })).toBeVisible()
  await expect(page.getByText('Пропущенные строки')).toBeVisible() // в примере есть одна ошибочная строка
  await page.getByRole('button', { name: 'Готово' }).click()

  await page.getByLabel('Поиск студентов').fill('Новый')
  await page.getByRole('link', { name: 'Новый Студент' }).click()
  await expect(page.getByRole('heading', { name: 'Активность по неделям' })).toBeVisible()
  await expect(page.getByRole('cell', { name: 'Неделя 11' })).toBeVisible()
})

test('студент не может открыть админку', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill('student@edu.kz')
  await page.getByLabel('Пароль').fill('study123')
  await page.getByRole('button', { name: 'Войти' }).click()
  await expect(page.getByRole('heading', { name: 'Мой прогноз' })).toBeVisible()
  await page.goto('/admin/users')
  await expect(page).toHaveURL(/\/me$/)
})
