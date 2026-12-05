"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

export const CLINICIAN_KEY_STORAGE = "endosignal-clinician-key";

export function getClinicianKey(): string | null {
  return typeof window === "undefined" ? null : sessionStorage.getItem(CLINICIAN_KEY_STORAGE);
}

export function signOut(router: ReturnType<typeof useRouter>) {
  sessionStorage.removeItem(CLINICIAN_KEY_STORAGE);
  router.replace("/clinician");
}

// Client-side gate only. The backend enforces the key on every clinician call.
export default function ClinicianGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  useEffect(() => {
    if (!getClinicianKey()) router.replace("/clinician");
    // eslint-disable-next-line react-hooks/set-state-in-effect -- sessionStorage is only readable after mount
    else setReady(true);
  }, [router]);
  if (!ready) return <div className="min-h-[50vh] p-10 text-center text-slate-600">Checking clinician access…</div>;
  return <>{children}</>;
}

export function ClinicianHeader({ right }: { right?: React.ReactNode }) {
  const router = useRouter();
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4">
        <Link href="/clinician/queue" className="font-black tracking-[0.14em] text-plum">ENDOSIGNAL <span className="ml-2 text-xs font-bold tracking-normal text-slate-400">Clinician</span></Link>
        <div className="flex items-center gap-5 text-sm font-bold">
          {right}
          <button type="button" onClick={() => signOut(router)} className="text-slate-500 hover:text-plum">Sign out</button>
        </div>
      </div>
    </header>
  );
}
