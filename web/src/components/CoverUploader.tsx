import { useRef, useState } from 'react'
import { Button } from 'tdesign-react'
import type { ChangeEvent } from 'react'
import {
  readImageDimensions,
  validateCoverDimensions,
  type ImageDimensions,
} from '../utils/coverValidation'

export interface CoverUploaderProps {
  disabled?: boolean
  currentImageUrl?: string | null
  probe?: (file: File) => Promise<ImageDimensions>
  upload: (file: File) => Promise<void>
}

/**
 * The dimension check happens before any request is issued: an invalid image
 * only produces an inline message, never a network call.
 */
export function CoverUploader({
  disabled = false,
  currentImageUrl,
  probe,
  upload,
}: CoverUploaderProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [uploadedName, setUploadedName] = useState<string | null>(null)

  async function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) {
      return
    }
    setError(null)
    setUploadedName(null)
    let dimensions: ImageDimensions
    try {
      dimensions = await (probe ?? readImageDimensions)(file)
    } catch {
      setError('无法读取图片尺寸，请换一张 PNG 或 JPEG 图片。')
      return
    }
    const result = validateCoverDimensions(dimensions.width, dimensions.height)
    if (!result.ok) {
      setError(result.message ?? '封面不符合要求。')
      return
    }
    setBusy(true)
    try {
      await upload(file)
      setUploadedName(file.name)
    } catch {
      setError('封面上传失败，请稍后重试。')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="cover-uploader">
      <div className="cover-preview">
        {currentImageUrl ? (
          <img src={currentImageUrl} alt="当前封面" />
        ) : (
          <span className="cover-placeholder">未上传</span>
        )}
      </div>
      <div className="cover-actions">
        <input
          ref={inputRef}
          type="file"
          accept="image/png,image/jpeg"
          data-testid="cover-input"
          className="cover-file-input"
          onChange={handleChange}
          disabled={disabled || busy}
        />
        <Button
          size="small"
          variant="outline"
          disabled={disabled || busy}
          loading={busy}
          onClick={() => inputRef.current?.click()}
        >
          选择封面
        </Button>
        <p className="cover-hint">PNG 或 JPEG，正方形，边长 1400–3000 像素。</p>
        {uploadedName ? (
          <p className="cover-success" data-testid="cover-success">
            已上传：{uploadedName}
          </p>
        ) : null}
        {error ? (
          <p className="cover-error" role="alert" data-testid="cover-error">
            {error}
          </p>
        ) : null}
      </div>
    </div>
  )
}
