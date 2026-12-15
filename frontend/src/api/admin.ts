import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, send, unwrap, type Schemas } from "./client";

export type UserFilter = "all" | "active" | "inactive" | "unverified" | "admins";

export function useAdminUsers(q: string, show: UserFilter, offset: number) {
  return useQuery({
    queryKey: ["admin", "users", q, show, offset],
    queryFn: () => unwrap(api.GET("/api/v1/admin/users", { params: { query: { q, show, offset, limit: 50 } } })),
    placeholderData: (prev) => prev,
  });
}

export function useAdminUser(id: string | undefined) {
  return useQuery({
    queryKey: ["admin", "user", id],
    enabled: !!id,
    queryFn: () => unwrap(api.GET("/api/v1/admin/users/{user_id}", { params: { path: { user_id: id! } } })),
  });
}

export function useAudit(userId: string | undefined, event: string, offset: number, limit = 50) {
  return useQuery({
    queryKey: ["admin", "audit", userId ?? "", event, offset, limit],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/admin/audit", {
          params: { query: { user_id: userId || undefined, event: event || undefined, offset, limit } },
        }),
      ),
    placeholderData: (prev) => prev,
  });
}

function useRefreshAdmin() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: ["admin"] });
}

export function useUpdateUser(id: string) {
  const refresh = useRefreshAdmin();
  return useMutation({
    mutationFn: (body: Schemas["AdminUserIn"]) => send(() => api.PATCH("/api/v1/admin/users/{user_id}", { params: { path: { user_id: id } }, body })),
    onSuccess: refresh,
  });
}

type Action = "log-out" | "reset-two-factor" | "send-password-reset";

export function useUserAction(id: string) {
  const refresh = useRefreshAdmin();
  return useMutation({
    mutationFn: (action: Action) => {
      const path = { params: { path: { user_id: id } } };
      if (action === "log-out") return send(() => api.POST("/api/v1/admin/users/{user_id}/log-out", path));
      if (action === "reset-two-factor") return send(() => api.POST("/api/v1/admin/users/{user_id}/reset-two-factor", path));
      return send(() => api.POST("/api/v1/admin/users/{user_id}/send-password-reset", path));
    },
    onSuccess: refresh,
  });
}

export function useDeleteUser(id: string) {
  const refresh = useRefreshAdmin();
  return useMutation({
    mutationFn: () => send(() => api.DELETE("/api/v1/admin/users/{user_id}", { params: { path: { user_id: id } } })),
    onSuccess: refresh,
  });
}
