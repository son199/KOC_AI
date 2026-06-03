# AI KOC Studio - Frontend Coding Guidelines

Tài liệu này hướng dẫn cách viết code Frontend thống nhất và chuẩn hóa cho hệ thống AI KOC Studio sử dụng **React 18**, **Vite**, **TypeScript**, **Zustand**, **TanStack Query v5 (React Query)**, và **Shadcn/ui**.

---

## 🗃 1. Quản Lý State Với Zustand
- Sử dụng **Zustand 4** cho Global Client State (như trạng thái form nháp KOC, theme, v.v.).
- Sử dụng `persist` middleware nếu muốn lưu trạng thái vào `localStorage` tự động (ví dụ: lưu bản nháp đang nhập dở của hồ sơ KOC).
- Ví dụ cấu hình store:
  ```typescript
  import { create } from 'zustand'
  import { persist, devtools } from 'zustand/middleware'
  import { KOCProfileCreate } from '../types/koc'

  interface KOCDraftState {
    draft: Partial<KOCProfileCreate>
    setDraftField: (key: keyof KOCProfileCreate, value: any) => void
    resetDraft: () => void
  }

  export const useKOCStore = create<KOCDraftState>()(
    devtools(
      persist(
        (set) => ({
          draft: {},
          setDraftField: (key, value) =>
            set((state) => ({ draft: { ...state.draft, [key]: value } })),
          resetDraft: () => set({ draft: {} }),
        }),
        { name: 'koc-studio-draft' }
      )
    )
  )
  ```

---

## 🌐 2. Quản Lý Server State Với TanStack Query v5
Mọi tương tác với API (GET, POST, PATCH, DELETE) phải đi qua TanStack Query để tận dụng bộ nhớ đệm (caching), tự động đồng bộ (refetching) và cập nhật trạng thái loading/error.

### 2.1 Sử dụng query keys và invalidation
- Khi thêm, sửa hoặc xóa dữ liệu thành công (mutation), hãy kích hoạt cơ chế `invalidateQueries` để cập nhật lại dữ liệu mới nhất:
  ```typescript
  import { useMutation, useQueryClient } from '@tanstack/react-query'
  import { kocApi } from '../lib/api'

  export const useCreateKOC = () => {
    const queryClient = useQueryClient()
    return useMutation({
      mutationFn: kocApi.create,
      onSuccess: () => {
        // Làm mới danh sách KOC sau khi tạo thành công
        queryClient.invalidateQueries({ queryKey: ['kocs'] })
      },
    })
  }
  ```

### 2.2 Polling (Kiểm tra trạng thái Celery Task)
- Với các long-running task từ Celery (như sinh ảnh visual identity, sinh giọng nói voice), chúng ta dùng cơ chế Polling bằng cách bật `refetchInterval` trong `useQuery`:
  ```typescript
  export const useTaskStatus = (taskId: string, enabled: boolean) => {
    return useQuery({
      queryKey: ['task', taskId],
      queryFn: () => kocApi.getTaskStatus(taskId),
      enabled: enabled && !!taskId,
      refetchInterval: (query) => {
        const status = query.state.data?.status
        // Dừng polling khi tác vụ đã hoàn thành hoặc thất bại
        if (status === 'SUCCESS' || status === 'FAILURE') return false
        return 3000 // Poll mỗi 3 giây
      },
    })
  }
  ```

---

## 📋 3. Biểu Mẫu (Form) Với React Hook Form & Zod
- Luôn sử dụng **React Hook Form** kết hợp với **Zod resolver** để biểu mẫu được kiểm chứng chặt chẽ (type-safe validation).
- Định nghĩa schema trùng khớp với Pydantic schema của backend:
  ```typescript
  import { z } from 'zod'
  import { useForm } from 'react-hook-form'
  import { zodResolver } from '@hookform/resolvers/zod'

  const kocFormSchema = z. z.object({
    name: z.string().min(2, 'Tên KOC tối thiểu phải có 2 ký tự').max(100),
    market: z.enum(['VN', 'ID', 'TH', 'MY', 'SG', 'PH']),
    audience: z.array(z.string()).min(1, 'Vui lòng thêm ít nhất một đối tượng mục tiêu'),
  })

  export const KOCProfileForm = () => {
    const form = useForm<z.infer<typeof kocFormSchema>>({
      resolver: zodResolver(kocFormSchema),
      defaultValues: { name: '', audience: [] },
    })
    
    // logic render form...
  }
  ```

---

## 🎨 4. Giao Diện & UI Standard
- Sử dụng các component của **Shadcn/ui** (Radix UI) để xây dựng form nhanh chóng và chuẩn accessibility.
- Stylings bằng **TailwindCSS**. Tránh viết CSS thuần tùy tiện, ngoại trừ khi viết các animation phức tạp.
- Sử dụng thư viện **Sonner** để hiển thị Toast thông báo trạng thái đẹp mắt và trực quan.
- Tận dụng icons từ **Lucide React**.

---

## 🔗 5. Axios Client & Interceptors
- Định nghĩa Axios instance trong `src/lib/api.ts`.
- Tự động gắn token JWT từ `localStorage` vào tiêu đề `Authorization` của mỗi request.
- Tự động bắt lỗi HTTP 401 để xóa session hết hạn và chuyển hướng người dùng về trang đăng nhập.
