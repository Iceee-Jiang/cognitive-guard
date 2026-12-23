# Demo Script

1. Start the app and open http://127.0.0.1:8000
2. Ask: `可以解释一下分部积分法吗？`
   - Expect Guard mode, structured Gate JSON, and a guided reply.
3. Ask: `帮我看一下这段 Python 为什么报 IndexError？`
   - Expect lower intervention / pass-through.
4. Enable 紧急放行 and ask a learning question again.
   - Expect L0 / 紧急放行.
5. Switch to 普通模型 and ask the same learning question.
   - Expect a direct mock or raw-model answer.

If the live API is unavailable, keep `MOCK_MODE=auto` and demonstrate the same flow with mock replies.
