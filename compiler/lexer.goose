let Identifier = 1;
let Number = 2;
let Punctuation = 3;
let End = 4;
let StringLiteral = 5;
let BytesLiteral = 6;
let FloatLiteral = 7;
let Feature = 8;
let Locality = 9;
let CharLiteral = 10;
let WideStringLiteral = 11;

struct Token {
    start: i64, end: i64, kind: i64, line_break: bool = false
}

struct Lexer {
    position: i64, limit: i64, previous: Token, current: Token, next: Token
}

var lexer = Lexer {
    position: 0, limit: 0,
    previous: Token { start: -1, end: -1, kind: End },
    current: Token { start: 0, end: 0, kind: End },
    next: Token { start: 0, end: 0, kind: End }
};
var maximum_lookahead = 0;

fn digit(c: u8) -> bool { return c >= '0' && c <= '9'; }
fn letter(c: u8) -> bool {
    let lowercase = c | 32;
    return (lowercase >= 'a' && lowercase <= 'z') || c == '_';
}

fn quoted_end(input: const u8[:], opening: i64) -> i64, bool {
    var position = opening + 1;
    while position < input.len {
        let c = input[position];
        if c == '"' { return position + 1, true; }
        if c == '\r' || c == '\n' { break; }
        if c == '\\' && position + 1 < input.len && input[position + 1] != '\r' && input[position + 1] != '\n' {
            position++;
        }
        position++;
    }
    return position, false;
}

fn source_quote_end(opening: i64, limit: i64) -> i64, bool {
    var position = opening + 1;
    while position < limit {
        let ch = source_byte(position);
        if ch == '"' { return position + 1, true; }
        if ch == '\r' || ch == '\n' { break; }
        if ch == '\\' && position + 1 < limit {
            let next = source_byte(position + 1);
            if next != '\r' && next != '\n' { position++; }
        }
        position++;
    }
    return position, false;
}

fn source_char_end(opening: i64, limit: i64) -> i64, bool {
    var position = opening + 1;
    while position < limit {
        let ch = source_byte(position);
        if ch == '\'' { return position + 1, true; }
        if ch == '\r' || ch == '\n' { break; }
        if ch == '\\' && position + 1 < limit {
            let next = source_byte(position + 1);
            if next != '\r' && next != '\n' { position++; }
        }
        position++;
    }
    return position, false;
}

// A source offset identifies a token even after the parser advances or replays a body.
fn lexeme(start: i64, limit: i64) -> Token {
    if start == limit { return Token { start: start, end: start, kind: End }; }
    let c = source_byte(start);
    var end = start + 1;
    if c == '#' && limit - start >= 8 &&
       token_matches(Token { start: start + 1, end: start + 8, kind: Identifier }, "feature") &&
       (start + 8 == limit || (!letter(source_byte(start + 8)) && !digit(source_byte(start + 8)))) {
        return Token { start: start, end: start + 8, kind: Feature };
    }
    if c == '#' && limit - start >= 9 &&
       token_matches(Token { start: start + 1, end: start + 9, kind: Identifier }, "locality") &&
       (start + 9 == limit || (!letter(source_byte(start + 9)) && !digit(source_byte(start + 9)))) {
        return Token { start: start, end: start + 9, kind: Locality };
    }
    if c == '\'' {
        let stop, _ = source_char_end(start, limit);
        return Token { start: start, end: stop, kind: CharLiteral };
    }
    let byte_string = c == 'b' && end < limit && source_byte(end) == '"';
    let wide_string = c == 'w' && end < limit && source_byte(end) == '"';
    if c == '"' || byte_string || wide_string {
        let stop, _ = source_quote_end(if byte_string || wide_string { end } else { start }, limit);
        let kind = if byte_string { BytesLiteral } else if wide_string { WideStringLiteral } else { StringLiteral };
        return Token { start: start, end: stop, kind: kind };
    }
    if digit(c) {
        if c == '0' && end < limit {
            let prefix = source_byte(end) | 32;
            if prefix == 'x' || prefix == 'b' {
                end++;
                while end < limit && (letter(source_byte(end)) || digit(source_byte(end))) { end++; }
                return Token { start: start, end: end, kind: Number };
            }
        }
        var floating = false;
        while end < limit && (digit(source_byte(end)) || source_byte(end) == '_') { end++; }
        if end + 1 < limit && source_byte(end) == '.' && digit(source_byte(end + 1)) {
            floating = true;
            end++;
            while end < limit && (digit(source_byte(end)) || source_byte(end) == '_') { end++; }
        }
        if end < limit && (source_byte(end) == 'e' || source_byte(end) == 'E') {
            floating = true;
            end++;
            if end < limit && (source_byte(end) == '+' || source_byte(end) == '-') { end++; }
        }
        while end < limit && (letter(source_byte(end)) || digit(source_byte(end))) { end++; }
        return Token { start: start, end: end, kind: if floating { FloatLiteral } else { Number } };
    }
    if letter(c) {
        while end < limit {
            let next = source_byte(end);
            if !letter(next) && !digit(next) { break; }
            end++;
        }
        return Token { start: start, end: end, kind: Identifier };
    }
    if end < limit {
        let next = source_byte(end);
        let pair = match c {
            '-' => next == '>',
            '=' => next == '>' || next == '=',
            '!' => next == '=',
            '<', '>' => next == c || next == '=',
            ':', '&', '|', '*' => next == c,
            _ => false
        };
        if pair { end++; }
        else if c == '.' && next == '.' && end + 1 < limit && source_byte(end + 1) == '.' {
            end += 2;
        }
    }
    return Token { start: start, end: end, kind: Punctuation };
}

fn block_comment_end(after_open: i64, limit: i64) -> i64, bool, bool {
    var position = after_open;
    var saw_newline = false;
    while position + 1 < limit {
        let ch = source_byte(position);
        if ch == '\r' || ch == '\n' { saw_newline = true; }
        if ch == '*' && source_byte(position + 1) == '/' {
            return position + 2, true, saw_newline;
        }
        position++;
    }
    return limit, false, saw_newline;
}

fn next_token() -> Token {
    var position = lexer.position;
    let limit = lexer.limit;
    var line_break = false;
    while position < limit {
        let c = source_byte(position);
        if c == '\r' || c == '\n' {
            line_break = true;
            position++;
        } else if c == ' ' || c == '\t' {
            position++;
        } else if c == '/' && position + 1 < limit && source_byte(position + 1) == '/' {
            position = line_comment_end(position + 2, limit);
        } else if c == '/' && position + 1 < limit && source_byte(position + 1) == '*' {
            let stop, closed, saw_newline = block_comment_end(position + 2, limit);
            if !closed { fail(position, "unterminated block comment"); }
            if saw_newline { line_break = true; }
            position = stop;
        } else { break; }
    }
    var token = lexeme(position, limit);
    token.line_break = line_break;
    lexer.position = token.end;
    return token;
}

// Braces are single-byte tokens outside comments and literals. The declaration
// pass and inactive target branches only need the matching closing brace.
fn skip_braced() -> bool {
    let limit = lexer.limit;
    var position = lexer.current.end;
    var depth = 1;
    while position < limit {
        let c = source_byte(position);
        position++;
        if c == '{' { depth++; }
        else if c == '}' {
            depth--;
            if depth == 0 {
                lexer.previous = Token { start: position - 1, end: position, kind: Punctuation };
                lexer.position = position;
                lexer.current = next_token();
                lexer.next = next_token();
                return true;
            }
        } else if c == '"' {
            let stop, closed = source_quote_end(position - 1, limit);
            if !closed { fail(position - 1, "unterminated string literal"); }
            position = stop;
        } else if c == '\'' {
            let stop, closed = source_char_end(position - 1, limit);
            if !closed { fail(position - 1, "unterminated character literal"); }
            position = stop;
        } else if c == '/' && position < limit && source_byte(position) == '/' {
            position = line_comment_end(position + 1, limit);
        } else if c == '/' && position < limit && source_byte(position) == '*' {
            let stop, closed, _ = block_comment_end(position + 1, limit);
            if !closed { fail(position - 1, "unterminated block comment"); }
            position = stop;
        }
    }
    lexer.current = Token { start: position, end: position, kind: End };
    return false;
}

fn start_lexer(start: i64, limit: i64) {
    lexer.position = start;
    lexer.limit = limit;
    lexer.previous = Token { start: -1, end: -1, kind: End };
    lexer.current = next_token();
    lexer.next = next_token();
}

fn advance_token() {
    lexer.previous = lexer.current;
    lexer.current = lexer.next;
    lexer.next = next_token();
}

fn token_offset() -> i64 { return lexer.current.start; }
fn at_number() -> bool { return lexer.current.kind == Number || lexer.current.kind == FloatLiteral; }

fn token_text(token: Token) -> const u8[:] { return source_spelling(token.start, token.end); }

fn spelling(offset: i64) -> const u8[:] {
    if offset == lexer.current.start { return token_text(lexer.current); }
    if offset == lexer.previous.start { return token_text(lexer.previous); }
    if offset == source_length() || source_byte(offset) == '\n' { return source_chars[..0]; }
    return token_text(lexeme(offset, source_length()));
}

fn token_matches(token: Token, word: const u8[:]) -> bool {
    if token.end - token.start != word.len { return false; }
    for index in word.len {
        if source_byte(token.start + index) != word[index] { return false; }
    }
    return true;
}

fn at(word: const u8[:]) -> bool { return token_matches(lexer.current, word); }

fn following(word: const u8[:]) -> bool {
    maximum_lookahead = 1;
    return token_matches(lexer.next, word);
}

fn new_line() -> bool { return lexer.previous.start >= 0 && lexer.current.line_break; }

// Diagnostics terminate compilation, so line numbers can be recovered on demand.
fn token_location(offset: i64) -> i64, i64 {
    var line = 1;
    var line_start = 0;
    var position = 0;
    while position < offset {
        let c = source_byte(position);
        position++;
        if c == '\r' || c == '\n' {
            if c == '\r' && position < offset && source_byte(position) == '\n' { position++; }
            line++;
            line_start = position;
        }
    }
    return line, offset - line_start + 1;
}
