"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import {
  apiFetch,
  performSingleFlightRefresh,
  setAccessToken,
  setOnLogoutCallback,
} from "@/lib/api-client";

export type UserRole = "admin" | "staff" | "customer";

export interface CustomerProfile {
  id: string;
  user_id: string;
  company_name: string | null;
  phone: string | null;
  billing_address: Record<string, unknown> | null;
  tax_id: string | null;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  email_verified_at: string | null;
  last_login_at: string | null;
  created_at: string;
  updated_at: string;
  customer_profile?: CustomerProfile | null;
}

export const ROLE_PERMISSIONS: Record<UserRole, Set<string>> = {
  admin: new Set([
    "user:manage",
    "product:read",
    "product:write",
    "plan:read",
    "plan:write",
    "tax:read",
    "tax:write",
    "discount:read",
    "discount:write",
    "template:read",
    "template:write",
    "subscription:read",
    "subscription:write",
    "subscription:confirm",
    "subscription:close",
    "invoice:read",
    "invoice:write",
    "invoice:confirm",
    "invoice:cancel",
    "invoice:send",
    "payment:read",
    "payment:record",
    "report:read",
    "portal:own",
  ]),
  staff: new Set([
    "product:read",
    "plan:read",
    "tax:read",
    "discount:read",
    "template:read",
    "subscription:read",
    "invoice:read",
    "payment:read",
    "report:read",
    "subscription:write",
    "subscription:confirm",
    "invoice:write",
    "invoice:confirm",
    "invoice:cancel",
    "invoice:send",
    "payment:record",
  ]),
  customer: new Set(["portal:own"]),
};

interface AuthContextValue {
  user: User | null;
  role: UserRole | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  hasPermission: (permission: string) => boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (data: {
    email: string;
    password: string;
    full_name: string;
    company_name?: string;
    phone?: string;
  }) => Promise<User>;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  const role = user?.role || null;
  const isAuthenticated = Boolean(user);

  const hasPermission = useCallback(
    (permission: string): boolean => {
      if (!role) return false;
      const perms = ROLE_PERMISSIONS[role];
      return perms ? perms.has(permission) : false;
    },
    [role],
  );

  const refreshUser = useCallback(async () => {
    try {
      const me = await apiFetch<User>("/api/v1/me");
      setUser(me);
    } catch {
      setUser(null);
      setAccessToken(null);
    }
  }, []);

  // Initial silent refresh on app load
  useEffect(() => {
    let mounted = true;

    async function initAuth() {
      try {
        const token = await performSingleFlightRefresh();
        if (token && mounted) {
          const me = await apiFetch<User>("/api/v1/me");
          if (mounted) setUser(me);
        } else if (mounted) {
          setUser(null);
        }
      } catch {
        if (mounted) setUser(null);
      } finally {
        if (mounted) setIsLoading(false);
      }
    }

    setOnLogoutCallback(() => {
      setUser(null);
      router.push("/login");
    });

    initAuth();

    return () => {
      mounted = false;
    };
  }, [router]);

  const login = useCallback(
    async (email: string, password: string): Promise<User> => {
      const response = await apiFetch<{
        access_token: string;
        user: User;
      }>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });

      setAccessToken(response.access_token);
      setUser(response.user);
      return response.user;
    },
    [],
  );

  const register = useCallback(
    async (data: {
      email: string;
      password: string;
      full_name: string;
      company_name?: string;
      phone?: string;
    }): Promise<User> => {
      const response = await apiFetch<{
        access_token: string;
        user: User;
      }>("/api/v1/auth/register", {
        method: "POST",
        body: JSON.stringify(data),
      });

      setAccessToken(response.access_token);
      setUser(response.user);
      return response.user;
    },
    [],
  );

  const logout = useCallback(async () => {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" });
    } catch {
      // Ignored: clear client state regardless
    } finally {
      setAccessToken(null);
      setUser(null);
      router.push("/login");
    }
  }, [router]);

  const logoutAll = useCallback(async () => {
    try {
      await apiFetch("/api/v1/auth/logout-all", { method: "POST" });
    } catch {
      // Ignored
    } finally {
      setAccessToken(null);
      setUser(null);
      router.push("/login");
    }
  }, [router]);

  return (
    <AuthContext.Provider
      value={{
        user,
        role,
        isLoading,
        isAuthenticated,
        hasPermission,
        login,
        register,
        logout,
        logoutAll,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
