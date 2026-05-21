#property strict
#property version   "1.00"
#property description "Perspect tick bridge for MetaTrader 5"

input string InpBackendUrl = "http://127.0.0.1:8000/collection/ticks";
input int InpFlushIntervalSeconds = 1;
input int InpBatchSize = 25;
input int InpRequestTimeoutMs = 3000;
input bool InpVerboseLogs = true;
input bool InpIncludeTerminalMetadata = true;

string g_tickBuffer[];
int g_pendingTicks = 0;
ulong g_sentTicks = 0;
ulong g_failedFlushes = 0;

int OnInit()
{
   ArrayResize(g_tickBuffer, 0);
   EventSetTimer(MathMax(1, InpFlushIntervalSeconds));

   if(InpVerboseLogs)
   {
      Print("PerspectTickBridge initialized for symbol ", _Symbol, " -> ", InpBackendUrl);
   }

   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason)
{
   FlushTicks();
   EventKillTimer();

   if(InpVerboseLogs)
   {
      Print("PerspectTickBridge stopped. Sent ticks=", (string)g_sentTicks, ", failed flushes=", (string)g_failedFlushes);
   }
}

void OnTick()
{
   MqlTick tick;
   if(!SymbolInfoTick(_Symbol, tick))
   {
      return;
   }

   QueueTick(tick);

   if(g_pendingTicks >= MathMax(1, InpBatchSize))
   {
      FlushTicks();
   }
}

void OnTimer()
{
   FlushTicks();
}

void QueueTick(const MqlTick &tick)
{
   int nextIndex = g_pendingTicks;
   ArrayResize(g_tickBuffer, nextIndex + 1);
   g_tickBuffer[nextIndex] = TickToJson(tick);
   g_pendingTicks++;
}

void FlushTicks()
{
   if(g_pendingTicks <= 0)
   {
      return;
   }

   string payload = BuildBatchPayload();
   string headers = "Content-Type: application/json\r\n";

   char requestBody[];
   char responseBody[];
   string responseHeaders = "";

   StringToCharArray(payload, requestBody, 0, StringLen(payload), CP_UTF8);

   ResetLastError();
   int statusCode = WebRequest("POST", InpBackendUrl, headers, InpRequestTimeoutMs, requestBody, responseBody, responseHeaders);
   int lastError = GetLastError();

   if(statusCode == 200)
   {
      g_sentTicks += (ulong)g_pendingTicks;
      if(InpVerboseLogs)
      {
         Print("PerspectTickBridge flush success. Batch=", (string)g_pendingTicks, ", status=", (string)statusCode);
      }
      ClearBuffer();
      return;
   }

   g_failedFlushes++;
   Print("PerspectTickBridge flush failed. Status=", (string)statusCode, ", LastError=", (string)lastError);
}

string BuildBatchPayload()
{
   string ticksJson = "";

   for(int i = 0; i < g_pendingTicks; i++)
   {
      if(i > 0)
      {
         ticksJson += ",";
      }
      ticksJson += g_tickBuffer[i];
   }

   return "{\"source\":\"metatrader\",\"ticks\":[" + ticksJson + "]}";
}

string TickToJson(const MqlTick &tick)
{
   string flagsJson = FlagsToJson((uint)tick.flags);
   string side = DetectSide(tick);
   string metadata = MetadataToJson(tick);

   return StringFormat(
      "{\"symbol\":\"%s\",\"timestamp\":\"%s\",\"bid\":%s,\"ask\":%s,\"last\":%s,\"volume\":%s,\"side\":\"%s\",\"flags\":%s,\"metadata\":%s}",
      JsonEscape(_Symbol),
      FormatTimestamp(tick.time_msc),
      DoubleToJson(tick.bid),
      DoubleToJson(tick.ask),
      DoubleToJson(tick.last),
      DoubleToJson(tick.volume_real),
      side,
      flagsJson,
      metadata
   );
}

string DetectSide(const MqlTick &tick)
{
   if((tick.flags & TICK_FLAG_BUY) == TICK_FLAG_BUY)
   {
      return "buy";
   }

   if((tick.flags & TICK_FLAG_SELL) == TICK_FLAG_SELL)
   {
      return "sell";
   }

   if(tick.last > 0.0 && tick.ask > 0.0 && tick.last >= tick.ask)
   {
      return "buy";
   }

   if(tick.last > 0.0 && tick.bid > 0.0 && tick.last <= tick.bid)
   {
      return "sell";
   }

   return "unknown";
}

string FlagsToJson(const uint flags)
{
   string items = "";
   bool first = true;

   AppendFlag(items, first, flags, TICK_FLAG_BID, "bid");
   AppendFlag(items, first, flags, TICK_FLAG_ASK, "ask");
   AppendFlag(items, first, flags, TICK_FLAG_LAST, "last");
   AppendFlag(items, first, flags, TICK_FLAG_VOLUME, "volume");
   AppendFlag(items, first, flags, TICK_FLAG_BUY, "buy");
   AppendFlag(items, first, flags, TICK_FLAG_SELL, "sell");

   return "[" + items + "]";
}

void AppendFlag(string &items, bool &first, const uint flags, const uint mask, const string label)
{
   if((flags & mask) != mask)
   {
      return;
   }

   if(!first)
   {
      items += ",";
   }

   items += "\"" + label + "\"";
   first = false;
}

string MetadataToJson(const MqlTick &tick)
{
   if(!InpIncludeTerminalMetadata)
   {
      return "{}";
   }

   return StringFormat(
      "{\"symbol_path\":\"%s\",\"time_msc\":%I64u,\"flags_raw\":%u,\"digits\":%d,\"point\":%s,\"tick_size\":%s,\"tick_value\":%s,\"contract_size\":%s,\"volume_min\":%s,\"volume_max\":%s,\"volume_step\":%s,\"currency_base\":\"%s\",\"currency_profit\":\"%s\",\"currency_margin\":\"%s\",\"asset_class\":\"%s\",\"venue\":\"%s\"}",
      JsonEscape(_Symbol),
      tick.time_msc,
      (uint)tick.flags,
      (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS),
      DoubleToJson(SymbolInfoDouble(_Symbol, SYMBOL_POINT)),
      DoubleToJson(SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE)),
      DoubleToJson(SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE)),
      DoubleToJson(SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE)),
      DoubleToJson(SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN)),
      DoubleToJson(SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX)),
      DoubleToJson(SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP)),
      JsonEscape(SymbolInfoString(_Symbol, SYMBOL_CURRENCY_BASE)),
      JsonEscape(SymbolInfoString(_Symbol, SYMBOL_CURRENCY_PROFIT)),
      JsonEscape(SymbolInfoString(_Symbol, SYMBOL_CURRENCY_MARGIN)),
      JsonEscape(DetectAssetClass()),
      JsonEscape(TerminalInfoString(TERMINAL_COMPANY))
   );
}

string DetectAssetClass()
{
   string path = SymbolInfoString(_Symbol, SYMBOL_PATH);
   string upperPath = path;
   StringToUpper(upperPath);

   if(StringFind(upperPath, "FOREX") >= 0)
   {
      return "forex";
   }

   if(StringFind(upperPath, "FUTURE") >= 0)
   {
      return "future";
   }

   if(StringFind(upperPath, "CFD") >= 0)
   {
      return "cfd";
   }

   return "unknown";
}

string DoubleToJson(const double value)
{
   if(value <= 0.0)
   {
      return "null";
   }

   return DoubleToString(value, 10);
}

string FormatTimestamp(const long timeMsc)
{
   datetime secondsPart = (datetime)(timeMsc / 1000);
   int millis = (int)(timeMsc % 1000);
   MqlDateTime tm;
   TimeToStruct(secondsPart, tm);

   return StringFormat(
      "%04d-%02d-%02dT%02d:%02d:%02d.%03dZ",
      tm.year,
      tm.mon,
      tm.day,
      tm.hour,
      tm.min,
      tm.sec,
      millis
   );
}

string JsonEscape(string value)
{
   StringReplace(value, "\\", "\\\\");
   StringReplace(value, "\"", "\\\"");
   return value;
}

void ClearBuffer()
{
   ArrayResize(g_tickBuffer, 0);
   g_pendingTicks = 0;
}
