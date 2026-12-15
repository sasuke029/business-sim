import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError, send, unwrap, type Me } from "./client";

/** The logged-in user, or null. */
export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: async (): Promise<Me | null> => {
      try {
        return await unwrap(api.GET("/api/v1/auth/me"));
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null;
        throw e;
      }
    },
    staleTime: 60_000,
    retry: false,
  });
}

/** After logging in or out, everything cached belonged to someone else. The "me" entry is
 * updated in place (not removed), so the header and other components watching it update too. */
function useFreshStart() {
  const qc = useQueryClient();
  return (me: Me | null) => {
    qc.setQueryData(["me"], me);
    qc.removeQueries({ predicate: (q) => !["me", "options"].includes(String(q.queryKey[0])) });
  };
}

export function useLogin() {
  const fresh = useFreshStart();
  return useMutation({
    mutationFn: (body: { email: string; password: string }) => send(() => api.POST("/api/v1/auth/login", { body })),
    onSuccess: (r) => {
      if (!r.two_factor_required) fresh(r.user ?? null);
    },
  });
}

export function useLoginTwoFactor() {
  const fresh = useFreshStart();
  return useMutation({
    mutationFn: (code: string) => send(() => api.POST("/api/v1/auth/login/two-factor", { body: { code } })),
    onSuccess: (r) => fresh(r.user ?? null),
  });
}

export function useLogout(everywhere = false) {
  const fresh = useFreshStart();
  return useMutation({
    mutationFn: () => send(() => (everywhere ? api.POST("/api/v1/auth/logout-everywhere") : api.POST("/api/v1/auth/logout"))),
    onSettled: () => fresh(null),
  });
}

export function useSignup() {
  return useMutation({
    mutationFn: (body: { email: string; name: string; password: string }) => send(() => api.POST("/api/v1/auth/signup", { body })),
  });
}

export function useVerifyEmail() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (token: string) => send(() => api.POST("/api/v1/auth/verify-email", { body: { token } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["me"] }),
  });
}

export function useResendVerification() {
  return useMutation({
    mutationFn: (email: string) => send(() => api.POST("/api/v1/auth/resend-verification", { body: { email } })),
  });
}

export function useForgotPassword() {
  return useMutation({
    mutationFn: (email: string) => send(() => api.POST("/api/v1/auth/forgot-password", { body: { email } })),
  });
}

export function useResetPassword() {
  return useMutation({
    mutationFn: (body: { token: string; password: string }) => send(() => api.POST("/api/v1/auth/reset-password", { body })),
  });
}

export function useChangePassword() {
  return useMutation({
    mutationFn: (body: { current_password: string; new_password: string }) =>
      send(() => api.POST("/api/v1/auth/change-password", { body })),
  });
}

export function useRename() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (name: string) => send(() => api.PATCH("/api/v1/auth/me", { body: { name } })),
    onSuccess: (me) => qc.setQueryData(["me"], me),
  });
}

export function useDeleteAccount() {
  const fresh = useFreshStart();
  return useMutation({
    mutationFn: (password: string) => send(() => api.DELETE("/api/v1/auth/me", { body: { password } })),
    onSuccess: () => fresh(null),
  });
}

export function useTwoFactorSetup() {
  return useMutation({ mutationFn: () => send(() => api.POST("/api/v1/auth/two-factor/setup")) });
}

export function useTwoFactorEnable() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (code: string) => send(() => api.POST("/api/v1/auth/two-factor/enable", { body: { code } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["me"] }),
  });
}

export function useTwoFactorDisable() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { password: string; code: string }) => send(() => api.POST("/api/v1/auth/two-factor/disable", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["me"] }),
  });
}

export function useNewRecoveryCodes() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (password: string) => send(() => api.POST("/api/v1/auth/two-factor/recovery-codes", { body: { password } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["me"] }),
  });
}
