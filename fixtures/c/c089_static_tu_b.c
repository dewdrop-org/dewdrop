static int secret_val = 30;
static int secret_fn(int x) { return x + secret_val; }
int c089_from_b(int x) { return secret_fn(x); }
