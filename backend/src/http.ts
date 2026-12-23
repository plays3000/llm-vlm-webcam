import express, { type ErrorRequestHandler } from "express";
import { z } from "zod";

export class Problem extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export const session = z.string().regex(/^[a-f0-9]{32}$/);
export const jpeg = z.string().min(4).max(500000).base64();
export const question = z
  .string()
  .trim()
  .min(1)
  .max(1000)
  .regex(/^[^\0\r\n]+$/);
export function server() {
  const app = express();
  app.disable("x-powered-by");
  app.use((_req, res, next) => {
    res.set({
      "Cache-Control": "no-store",
      "X-Frame-Options": "DENY",
      "X-Content-Type-Options": "nosniff",
    });
    next();
  });
  return app;
}
export const errors: ErrorRequestHandler = (e, _req, res, _next) => {
  if (e instanceof Problem) res.status(e.status).json({ error: e.message });
  else if (e instanceof z.ZodError || e.status === 400 || e.status === 413)
    res.status(400).json({ error: "입력 형식이나 크기를 확인하세요." });
  else
    res
      .status(502)
      .json({
        error: "서버 연결 또는 추론 실패. 주소, VPN과 서버 상태를 확인하세요.",
      });
};
