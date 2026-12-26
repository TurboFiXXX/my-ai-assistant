import { useEffect } from "react";
import { useApp } from "./AppContext";

/** Запускает загрузку данных экрана только после поднятия Python-моста. */
export function useBridgeLoad(loader: () => void | Promise<void>) {
  const { bridgeReady } = useApp();
  useEffect(() => {
    if (bridgeReady) void loader();
  }, [bridgeReady, loader]);
}
