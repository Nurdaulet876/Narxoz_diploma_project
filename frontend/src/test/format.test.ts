import { factorText, pct, sinceText } from '../lib/format'

describe('форматирование', () => {
  it('проценты', () => {
    expect(pct(0.734)).toBe('73%')
    expect(pct(null)).toBe('—')
    expect(pct(0.9999)).toBe('>99%')
    expect(pct(0.001)).toBe('<1%')
  })
  it('давность активности', () => {
    expect(sinceText(3)).toBe('на этой неделе')
    expect(sinceText(14)).toBe('14 дн. назад')
  })
  it('объяснение фактора со средним по выборке', () => {
    expect(factorText({ feature: 'avg_clicks', value: 12.4, mean: 45.2, contribution: 0.8 })).toBe('Клики в LMS в неделю: 12 (в среднем 45)')
    expect(factorText({ feature: 'late_ratio', value: 0.5, mean: 0.1, contribution: 0.3 })).toContain('50%')
  })
})
