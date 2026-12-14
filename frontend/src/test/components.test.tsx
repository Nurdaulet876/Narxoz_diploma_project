import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { DistBar, Pager, RiskBadge, RiskCell } from '../components/ui'

describe('компоненты', () => {
  it('бейдж риска', () => {
    render(<RiskBadge level="high" />)
    expect(screen.getByText('Высокий')).toHaveClass('bdg', 'high')
  })
  it('ячейка риска без прогноза', () => {
    render(<RiskCell p={null} level="none" />)
    expect(screen.getByText('—')).toBeInTheDocument()
  })
  it('шкала распределения подписана для скринридеров', () => {
    render(<DistBar stats={{ n: 10, high: 2, medium: 3, low: 5, none: 0 }} />)
    expect(screen.getByRole('img')).toHaveAttribute('aria-label', expect.stringContaining('Высокий риск 2'))
  })
  it('пагинация переключает страницы', async () => {
    const onPage = vi.fn()
    render(<Pager page={1} pages={3} total={25} size={10} onPage={onPage} />)
    expect(screen.getByText('← Назад')).toBeDisabled()
    await userEvent.click(screen.getByText('Вперёд →'))
    expect(onPage).toHaveBeenCalledWith(2)
  })
})
