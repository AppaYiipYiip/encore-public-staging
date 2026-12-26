/// The largest whole number a browser's numbers hold exactly (2^53 - 1): the "no upper bound" of a `clamp`. Written out, because
/// `1 << 53` is 0 when compiled to JavaScript (shifts work on 32 bits there).
const int maxSafeInt = 9007199254740991;
