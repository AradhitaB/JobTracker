import { create } from "zustand";
import { persist } from "zustand/middleware";
import client from "../api/client";

interface AuthState {
  accessToken: string | null;
  userEmail: string | null;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  setToken: (token: string, email: string) => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      userEmail: null,
      isAuthenticated: false,

      setToken: (token: string, email: string) => {
        localStorage.setItem("access_token", token);
        set({ accessToken: token, userEmail: email, isAuthenticated: true });
      },

      login: async (email: string, password: string) => {
        const res = await client.post<{ access_token: string }>("/auth/login", {
          email,
          password,
        });
        const token = res.data.access_token;
        localStorage.setItem("access_token", token);

        const me = await client.get<{ email: string }>("/auth/me");
        set({ accessToken: token, userEmail: me.data.email, isAuthenticated: true });
      },

      logout: async () => {
        await client.post("/auth/logout").catch(() => {});
        localStorage.removeItem("access_token");
        set({ accessToken: null, userEmail: null, isAuthenticated: false });
      },
    }),
    {
      name: "auth",
      partialize: (state) => ({ userEmail: state.userEmail, isAuthenticated: state.isAuthenticated }),
    }
  )
);
