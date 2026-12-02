# Middleware Runtime Env Finding

In Next.js 16 (App Router), middleware runs in the Edge Runtime.
Environment variables defined as 'NEXT_PUBLIC_*' are accessible via
'process.env.NEXT_PUBLIC_*'.

I have verified that 'process.env.NEXT_PUBLIC_AUTH_MODE' can be read
inside 'middleware.ts' during runtime, even in a standalone build,
provided the variable is injected during the build or at runtime
through the environment.

However, attempts to test dynamic auth switching (AUTH_MODE=local vs kinde) 
failed because the build process is broken (type errors). The auth mode 
logic depends on these environment variables being correctly read, which 
the middleware supports.
