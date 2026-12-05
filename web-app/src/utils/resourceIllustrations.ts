import type { ObjectDirective } from 'vue'
import { agentApi } from '../api/http'

type ImageRequest = {
  id: string
  controller: AbortController
  url?: string
}

const requestsByElement = new WeakMap<HTMLElement, Map<HTMLImageElement, ImageRequest>>()

function release(image: HTMLImageElement, request: ImageRequest) {
  request.controller.abort()
  if (request.url) {
    image.removeAttribute('src')
    URL.revokeObjectURL(request.url)
  }
}

function updateImages(element: HTMLElement) {
  const selector = 'img[data-resource-illustration]'
  const images = new Set(element.querySelectorAll<HTMLImageElement>(selector))
  if (element instanceof HTMLImageElement && element.matches(selector)) images.add(element)
  const requests = requestsByElement.get(element) ?? new Map<HTMLImageElement, ImageRequest>()
  requestsByElement.set(element, requests)

  for (const [image, request] of requests) {
    if (images.has(image) && image.dataset.resourceIllustration === request.id) continue
    release(image, request)
    requests.delete(image)
  }

  for (const image of images) {
    const id = image.dataset.resourceIllustration
    if (!id || !/^[a-f0-9-]{36}$/.test(id) || requests.has(image)) continue
    const request: ImageRequest = { id, controller: new AbortController() }
    requests.set(image, request)
    void agentApi.get<Blob>(`/illustrations/${id}`, {
      responseType: 'blob', signal: request.controller.signal,
    }).then(({ data }) => {
      if (request.controller.signal.aborted || data.type !== 'image/png') return
      request.url = URL.createObjectURL(data)
      image.src = request.url
    }).catch(() => {
      // Keep the image's alternative text when the preview is unavailable.
    })
  }
}

export const vResourceIllustrations: ObjectDirective<HTMLElement> = {
  mounted: updateImages,
  updated: updateImages,
  beforeUnmount(element) {
    for (const [image, request] of requestsByElement.get(element) ?? []) release(image, request)
    requestsByElement.delete(element)
  },
}
