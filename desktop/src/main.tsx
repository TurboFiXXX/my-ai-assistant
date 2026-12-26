import React from "react";
import { createRoot } from "react-dom/client";
import sprite from "./sprite.svg?raw";
import "./styles.css";
import App from "./App";

const holder = document.createElement("div");
holder.innerHTML = sprite;
if (holder.firstElementChild) document.body.prepend(holder.firstElementChild);

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
