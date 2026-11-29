<!-- Source: https://plugins.exteragram.app/docs/partial-hooks -->

# Partial Hooks

Hook a single call, field access, string literal or return value inside one method instead of the whole method.

## Introduction

A regular Xposed hook intercepts a method everywhere it is called. A partial hook changes one
place inside one method. The rest of the app keeps the original behavior.

For example, `UserObject.getUserName(user)` is called from dozens of screens. A partial hook on that call inside
`DialogCell.buildLayout()` changes names in the chat list only. The chat header and the profile still show the real
name.

Partial hooks are available from SDK `1.4.6.4` on app builds with exteraHook 1.0. On older app builds every
`hook_*` method below raises `PluginError`.

| Method | Intercepts |
| `hook_call_site(in_method, callee, callback)` | calls to `callee` made from `in_method` |
| `hook_field_read(in_method, field, callback)` | reads of `field` in `in_method` |
| `hook_field_write(in_method, field, callback)` | writes of `field` in `in_method` |
| `hook_string_constant(in_method, text, callback)` | the string literal `text` in `in_method` |
| `hook_return_value(in_method, callback)` | values returned by `in_method` |

Every method also takes `occurrence` (default `-1`, all places) and `priority` (same meaning as for Xposed hooks).
`occurrence` counts matching places in bytecode order, starting at `0`.

Each method returns a handle, or `None` if the hook could not be installed; the reason is in the plugin log. Hooks
are removed automatically when the plugin is unloaded. To remove one earlier, pass its handle to
`self.unhook_partial(handle)`.

## The callback

The callback receives a `PartialChain` and returns the value the hooked place should produce.

| Member | Meaning |
| `chain.proceed()` | runs the original call, read, write or instruction and returns its result |
| `chain.proceed(*args)` | the same with new arguments (new value for writes and instruction hooks) |
| `chain.args`, `chain.arg(i)` | call arguments; `[value]` for field writes, string constants and return values |
| `chain.this_object` | receiver of the call or owner of the field; `None` for static members and instruction hooks |
| `chain.caller` | `this` of `in_method`; `None` when `in_method` is static |
| `chain.throw_to_caller(e)` | throws `e` to the code of `in_method` |
| `chain.java` | the underlying Java `Chain` |

Not calling `proceed()` skips the original: the call is not made, the field is not written. Return the value the
code should see instead.

Python numbers are converted to the Java type the hooked place expects, so returning `chain.proceed() + 1` from a hook
on an `int` call works. If the callback raises, the error goes to the plugin log and the app continues as if the
hook were not there.

## Finding targets

Partial hooks need the method that contains the place (`in_method`) and, for calls and fields, the target member.
Find them with the reflection helpers from `hook_utils`:

```python
from hook_utils import get_field, get_method
 
build_layout = get_method("org.telegram.ui.Cells.DialogCell", "buildLayout")
get_user_name = get_method("org.telegram.messenger.UserObject", "getUserName", "org.telegram.tgnet.TLRPC$User")
views = get_field("org.telegram.tgnet.TLRPC$Message", "views")
format_short_number = get_method("org.telegram.messenger.LocaleController", "formatShortNumber", "int", "int[]")
```

Nested classes use `$` (`TLRPC$User`), primitives and arrays are written as in Java (`"int"`, `"boolean[]"`).
If a helper returns `None`, the `hook_*` method logs which target is missing and returns `None` too.

## Examples

### Change one call

```python
def star_name(chain):
    name = chain.proceed()
    return name if name is None else "✦ " + name
 
self.hook_call_site(build_layout, get_user_name, star_name)
```

Pass new arguments to the original call with `chain.proceed(...)`:

```python
self.hook_call_site(in_method, set_text, lambda chain: chain.proceed(chain.arg(0).upper()))
```

### Read a field differently

```python
measure_time = get_method(
    "org.telegram.ui.Cells.ChatMessageCell", "measureTime", "org.telegram.messenger.MessageObject"
)
self.hook_field_read(measure_time, views, lambda chain: chain.proceed() * 10)
```

Only the counter drawn in the message bubble changes; the message object keeps the real value.

### Change or skip a field write

```python
def clamp(chain):
    return chain.proceed(min(chain.arg(0), 100))
 
self.hook_field_write(in_method, field, clamp)
self.hook_field_write(other_method, field, lambda chain: None)
```

The second hook skips the write entirely.

### Replace a string literal

```python
self.hook_string_constant(format_short_number, "K", lambda chain: "к")
```

The literal must match the Java source exactly. Strings loaded from resources (`LocaleController.getString`) are not
literals; hook the call instead.

### Filter return values

```python
format_user_status = get_method(
    "org.telegram.messenger.LocaleController", "formatUserStatus",
    "int", "org.telegram.tgnet.TLRPC$User", "boolean[]", "boolean[]", "boolean[]",
)
 
def clock(chain):
    status = chain.proceed()
    return status if status is None else "◷ " + status
 
self.hook_return_value(format_user_status, clock)
```

The callback runs for every `return` in the method. Unlike an `after` hook, it runs inside the method, so other hooks
on `formatUserStatus` see the changed value.

### Complete plugin

`examples/partial_hooks_demo.plugin` in the SDK repository combines all of the above.

## Limitations

Inlined methods

If the app has already compiled a method together with the code that calls it, a hook installed later is not seen
by that caller until the screen is recreated or the app restarts. Install partial hooks in `on_plugin_load`. This
applies to regular Xposed hooks too.

- `in_method` cannot be a constructor, an abstract method or a native method. Calls to constructors (`new X(...)`)
cannot be hooked.

- Two hooks on the same target in the same method may not overlap: an all-occurrences hook and a hook on one
occurrence of the same call cannot be installed together. Hooks on different targets combine freely, and partial
hooks combine with a regular Xposed hook on `in_method`.

- `hook_return_value` needs a method that returns a value.

- The first partial hook in a method takes a few milliseconds while the method is rewritten. Members used by that
method may become `public` for the rest of the process. This does not change behavior, but reflection sees the
added modifier.

- Methods of protected app components (plugin management, security, wallet) cannot be hooked, and neither can calls
to them; such hooks return `None`.

Previous

Xposed Method Hooking

Next

Android Utilities
