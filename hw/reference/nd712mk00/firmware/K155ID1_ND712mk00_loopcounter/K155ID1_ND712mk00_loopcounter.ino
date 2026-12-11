/* カソード制御ピン */
const int CPIN_B0 = 32;
const int CPIN_B1 = 33;
const int CPIN_B2 = 25;
const int CPIN_B3 = 26;
const int CPIN_Dt = 27;
/* アノード制御ピン */
const int APIN_1 = 5;
const int APIN_2 = 17;
const int APIN_3 = 16;
const int APIN_4 = 4;
const int APIN_5 = 14;
const int APIN_6 = 12;
const int APIN_7 = 13;

long number;
int dotFlag;

/* カソード指示関数 */
void cathodeSet(int n, int withDot) { 
  digitalWrite(CPIN_B0, n&B0001);
  digitalWrite(CPIN_B1, n&B0010);
  digitalWrite(CPIN_B2, n&B0100);
  digitalWrite(CPIN_B3, n&B1000);
  digitalWrite(CPIN_Dt, !!(withDot));
}

/* 点灯関数 */
void lightup(long n, int withDot) { 
  long mem = n;
  //1桁目表示
  cathodeSet( mem%10, withDot&B0000001 );
  digitalWrite( APIN_1, HIGH );
  delayMicroseconds(1328);
  digitalWrite( APIN_1, LOW );
  delayMicroseconds(100); //100us以下だとゴーストが発生

  mem = mem / 10;
  //2桁目表示
  cathodeSet( mem%10, withDot&B0000010 );
  digitalWrite( APIN_2, HIGH );
  delayMicroseconds(1328);
  digitalWrite( APIN_2, LOW );
  delayMicroseconds(100); //100us以下だとゴーストが発生

  mem = mem / 10;
  //3桁目表示
  cathodeSet( mem%10, withDot&B0000100 );
  digitalWrite( APIN_3, HIGH );
  delayMicroseconds(1328);
  digitalWrite( APIN_3, LOW );
  delayMicroseconds(100); //100us以下だとゴーストが発生

  mem = mem / 10;
  //4桁目表示
  cathodeSet( mem%10, withDot&B0001000 );
  digitalWrite( APIN_4, HIGH );
  delayMicroseconds(1328);
  digitalWrite( APIN_4, LOW );
  delayMicroseconds(100); //100us以下だとゴーストが発生

  mem = mem / 10;
  //5桁目表示
  cathodeSet( mem%10, withDot&B0010000 );
  digitalWrite( APIN_5, HIGH );
  delayMicroseconds(1328);
  digitalWrite( APIN_5, LOW );
  delayMicroseconds(100); //100us以下だとゴーストが発生

  mem = mem / 10;
  //6桁目表示
  cathodeSet( mem%10, withDot&B0100000 );
  digitalWrite( APIN_6, HIGH );
  delayMicroseconds(1328);
  digitalWrite( APIN_6, LOW );
  delayMicroseconds(100); //100us以下だとゴーストが発生

  mem = mem / 10;
  //7桁目表示
  cathodeSet( mem%10, withDot&B1000000 );
  digitalWrite( APIN_7, HIGH );
  delayMicroseconds(1328);
  digitalWrite( APIN_7, LOW );
  delayMicroseconds(100); //100us以下だとゴーストが発生
}


void setup() {
  pinMode(APIN_1, OUTPUT);
  pinMode(APIN_2, OUTPUT);
  pinMode(APIN_3, OUTPUT);
  pinMode(APIN_4, OUTPUT);
  pinMode(APIN_5, OUTPUT);
  pinMode(APIN_6, OUTPUT);
  pinMode(APIN_7, OUTPUT);
  digitalWrite(APIN_1, LOW);
  digitalWrite(APIN_2, LOW);
  digitalWrite(APIN_3, LOW);
  digitalWrite(APIN_4, LOW);
  digitalWrite(APIN_5, LOW);
  digitalWrite(APIN_6, LOW);
  digitalWrite(APIN_7, LOW);
  
  pinMode(CPIN_B0, OUTPUT);
  pinMode(CPIN_B1, OUTPUT);
  pinMode(CPIN_B2, OUTPUT);
  pinMode(CPIN_B3, OUTPUT);
  pinMode(CPIN_Dt, OUTPUT);
  digitalWrite(CPIN_B0, HIGH);
  digitalWrite(CPIN_B1, HIGH);
  digitalWrite(CPIN_B2, HIGH);
  digitalWrite(CPIN_B3, HIGH);
  digitalWrite(CPIN_Dt, HIGH);

  number = 0;
  dotFlag = B1111111;
}

void loop() {
  /* 0～9まで順に光らせる */
  lightup(number, dotFlag);
  ++number;
}
