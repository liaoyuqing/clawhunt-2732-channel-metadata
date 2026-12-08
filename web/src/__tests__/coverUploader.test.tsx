import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { CoverUploader } from '../components/CoverUploader'

function selectFile(name = 'cover.png') {
  const input = screen.getByTestId('cover-input') as HTMLInputElement
  const file = new File(['binary'], name, { type: 'image/png' })
  fireEvent.change(input, { target: { files: [file] } })
  return file
}

describe('CoverUploader', () => {
  it('shows an error for a 1000x1000 cover and never calls the API', async () => {
    const probe = vi.fn().mockResolvedValue({ width: 1000, height: 1000 })
    const upload = vi.fn()
    render(<CoverUploader probe={probe} upload={upload} />)

    selectFile()

    const error = await screen.findByTestId('cover-error')
    expect(error).toHaveTextContent('1400')
    expect(probe).toHaveBeenCalledTimes(1)
    expect(upload).not.toHaveBeenCalled()
  })

  it('shows an error for a non-square cover and never calls the API', async () => {
    const probe = vi.fn().mockResolvedValue({ width: 2000, height: 1500 })
    const upload = vi.fn()
    render(<CoverUploader probe={probe} upload={upload} />)

    selectFile()

    const error = await screen.findByTestId('cover-error')
    expect(error).toHaveTextContent('正方形')
    expect(upload).not.toHaveBeenCalled()
  })

  it('uploads exactly once when the cover is valid', async () => {
    const probe = vi.fn().mockResolvedValue({ width: 2000, height: 2000 })
    const upload = vi.fn().mockResolvedValue(undefined)
    render(<CoverUploader probe={probe} upload={upload} />)

    selectFile('square.png')

    await waitFor(() => expect(upload).toHaveBeenCalledTimes(1))
    expect(await screen.findByTestId('cover-success')).toHaveTextContent('square.png')
    expect(screen.queryByTestId('cover-error')).toBeNull()
  })

  it('reports an unreadable image without uploading', async () => {
    const probe = vi.fn().mockRejectedValue(new Error('unreadable'))
    const upload = vi.fn()
    render(<CoverUploader probe={probe} upload={upload} />)

    selectFile()

    expect(await screen.findByTestId('cover-error')).toHaveTextContent('无法读取图片尺寸')
    expect(upload).not.toHaveBeenCalled()
  })
})
