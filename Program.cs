using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Windows.Forms;

class Program
{
    [STAThread]
    static void Main()
    {
        ApplicationConfiguration.Initialize();
        Application.Run(new GameForm());
    }
}

enum GameAction { Deal, Hit, Stand }

enum Difficulty { Easy, Hard }

class InvalidBetException : Exception
{
    public InvalidBetException(string message) : base(message)
    {
    }
}

class Card
{
    static readonly string[] Suits = { "♠", "♣", "♥", "♦" };

    public int Rank { get; }
    public int Suit { get; }

    public Card(int rank, int suit)
    {
        Rank = rank;
        Suit = suit;
    }

    public bool IsAce
    {
        get { return Rank == 1; }
    }

    public bool IsRed
    {
        get { return Suit >= 2; }
    }

    public int Points
    {
        get
        {
            if (Rank == 1) return 11;
            if (Rank >= 10) return 10;
            return Rank;
        }
    }

    public string RankName
    {
        get
        {
            if (Rank == 1) return "A";
            if (Rank == 11) return "J";
            if (Rank == 12) return "Q";
            if (Rank == 13) return "K";
            return Rank.ToString();
        }
    }

    public string SuitSymbol
    {
        get { return Suits[Suit]; }
    }
}

class Deck
{
    readonly Random rng;
    readonly List<Card> cards = new List<Card>();

    public Deck(Random rng)
    {
        this.rng = rng;
        Refill();
    }

    public int Count
    {
        get { return cards.Count; }
    }

    void Refill()
    {
        cards.Clear();
        for (int suit = 0; suit < 4; suit++)
            for (int rank = 1; rank <= 13; rank++)
                cards.Add(new Card(rank, suit));

        for (int i = cards.Count - 1; i > 0; i--)
        {
            int j = rng.Next(i + 1);
            Card tmp = cards[i];
            cards[i] = cards[j];
            cards[j] = tmp;
        }
    }

    public Card Draw()
    {
        if (cards.Count == 0)
            Refill();
        Card card = cards[cards.Count - 1];
        cards.RemoveAt(cards.Count - 1);
        return card;
    }
}

abstract class Participant
{
    readonly List<Card> cards = new List<Card>();

    public IReadOnlyList<Card> Cards
    {
        get { return cards; }
    }

    public abstract string Name { get; }

    public int Score
    {
        get
        {
            int sum = 0;
            int aces = 0;
            foreach (Card card in cards)
            {
                sum += card.Points;
                if (card.IsAce) aces++;
            }
            while (sum > 21 && aces > 0)
            {
                sum -= 10;
                aces--;
            }
            return sum;
        }
    }

    public void Add(Card card)
    {
        cards.Add(card);
    }

    public void Clear()
    {
        cards.Clear();
    }

    public abstract bool CanTakeCard();
}

class Player : Participant
{
    public override string Name
    {
        get { return "Вы"; }
    }

    public override bool CanTakeCard()
    {
        return Score < 21;
    }
}

class Dealer : Participant
{
    public int StandOn { get; }

    public Dealer(int standOn)
    {
        StandOn = standOn;
    }

    public override string Name
    {
        get { return "Дилер"; }
    }

    public override bool CanTakeCard()
    {
        return Score < StandOn;
    }
}

class RecordEntry
{
    public Difficulty Level { get; set; }
    public int Wins { get; set; }
    public int Losses { get; set; }
    public int BestChips { get; set; }
}

static class RecordsStorage
{
    static readonly string FilePath = Path.Combine(AppContext.BaseDirectory, "records.txt");

    public static string Location
    {
        get { return FilePath; }
    }

    static List<RecordEntry> Defaults()
    {
        List<RecordEntry> list = new List<RecordEntry>();
        list.Add(new RecordEntry { Level = Difficulty.Easy });
        list.Add(new RecordEntry { Level = Difficulty.Hard });
        return list;
    }

    public static List<RecordEntry> Load()
    {
        List<RecordEntry> list = Defaults();
        if (!File.Exists(FilePath))
            return list;

        try
        {
            foreach (string line in File.ReadAllLines(FilePath))
            {
                if (string.IsNullOrWhiteSpace(line))
                    continue;
                string[] parts = line.Split(';');
                Difficulty level = (Difficulty)Enum.Parse(typeof(Difficulty), parts[0]);
                RecordEntry entry = list.Find(x => x.Level == level);
                if (entry == null)
                    continue;
                entry.Wins = int.Parse(parts[1]);
                entry.Losses = int.Parse(parts[2]);
                entry.BestChips = int.Parse(parts[3]);
            }
        }
        catch (Exception ex) when (ex is FormatException || ex is ArgumentException ||
                                   ex is IndexOutOfRangeException || ex is OverflowException ||
                                   ex is IOException || ex is UnauthorizedAccessException)
        {
            return Defaults();
        }
        return list;
    }

    public static void Save(List<RecordEntry> list)
    {
        List<string> lines = new List<string>();
        foreach (RecordEntry entry in list)
            lines.Add($"{entry.Level};{entry.Wins};{entry.Losses};{entry.BestChips}");
        File.WriteAllLines(FilePath, lines);
    }
}

class CardControl : Control
{
    readonly Card card;
    readonly bool hidden;

    public CardControl(Card card, bool hidden)
    {
        this.card = card;
        this.hidden = hidden;
        Size = new Size(64, 92);
        Margin = new Padding(5);
        DoubleBuffered = true;
        SetStyle(ControlStyles.SupportsTransparentBackColor, true);
        BackColor = Color.Transparent;
    }

    static GraphicsPath RoundedRect(Rectangle r, int radius)
    {
        int d = radius * 2;
        GraphicsPath path = new GraphicsPath();
        path.AddArc(r.X, r.Y, d, d, 180, 90);
        path.AddArc(r.Right - d, r.Y, d, d, 270, 90);
        path.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
        path.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
        path.CloseFigure();
        return path;
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        Graphics g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;

        Rectangle rect = new Rectangle(1, 1, Width - 3, Height - 3);
        using GraphicsPath path = RoundedRect(rect, 9);

        StringFormat center = new StringFormat();
        center.Alignment = StringAlignment.Center;
        center.LineAlignment = StringAlignment.Center;

        if (hidden)
        {
            using SolidBrush back = new SolidBrush(Color.FromArgb(38, 66, 140));
            g.FillPath(back, path);
            using Pen border = new Pen(Color.FromArgb(210, 220, 245), 1.5f);
            g.DrawPath(border, path);
            Rectangle inner = Rectangle.Inflate(rect, -7, -7);
            using GraphicsPath innerPath = RoundedRect(inner, 5);
            using Pen innerPen = new Pen(Color.FromArgb(120, 150, 215), 1.5f);
            g.DrawPath(innerPen, innerPath);
            using Font q = new Font("Segoe UI", 20, FontStyle.Bold);
            g.DrawString("?", q, Brushes.White, new RectangleF(0, 0, Width, Height), center);
            return;
        }

        using SolidBrush face = new SolidBrush(Color.FromArgb(252, 252, 248));
        g.FillPath(face, path);
        using Pen edge = new Pen(Color.FromArgb(170, 170, 160), 1.2f);
        g.DrawPath(edge, path);

        Color ink = card.IsRed ? Color.FromArgb(200, 40, 45) : Color.FromArgb(30, 32, 36);
        using SolidBrush inkBrush = new SolidBrush(ink);
        using Font fRank = new Font("Segoe UI", 12, FontStyle.Bold);
        using Font fSmall = new Font("Segoe UI Symbol", 10);
        using Font fBig = new Font("Segoe UI Symbol", 26);

        g.DrawString(card.RankName, fRank, inkBrush, 5, 3);
        g.DrawString(card.SuitSymbol, fSmall, inkBrush, 5, 22);
        g.DrawString(card.SuitSymbol, fBig, inkBrush, new RectangleF(0, 14, Width, Height - 14), center);
    }
}

class GameForm : Form
{
    const int StartChips = 100;
    const string Version = "v1.0";

    static readonly Color Felt = Color.FromArgb(18, 84, 58);
    static readonly Color FeltDark = Color.FromArgb(10, 52, 36);
    static readonly Color Gold = Color.FromArgb(255, 215, 100);
    static readonly Color TextLight = Color.FromArgb(232, 242, 236);
    static readonly Color WinColor = Color.FromArgb(150, 235, 170);
    static readonly Color LoseColor = Color.FromArgb(255, 160, 150);

    readonly Random rng = new Random();
    readonly Player player = new Player();
    Dealer dealer = new Dealer(16);
    Deck deck;
    Difficulty level = Difficulty.Easy;
    int chips;
    int bet;
    bool inRound;

    readonly Panel pnlMenu = new Panel();
    readonly Panel pnlGame = new Panel();
    readonly RadioButton rbEasy = new RadioButton();
    readonly RadioButton rbHard = new RadioButton();

    readonly Label lblChips = new Label();
    readonly Panel pnlBarBack = new Panel();
    readonly Panel pnlBar = new Panel();
    readonly Label lblDealer = new Label();
    readonly Label lblPlayer = new Label();
    readonly Label lblMsg = new Label();
    readonly Label lblError = new Label();
    readonly FlowLayoutPanel pnlDealer = new FlowLayoutPanel();
    readonly FlowLayoutPanel pnlPlayer = new FlowLayoutPanel();
    readonly TextBox txtBet = new TextBox();
    readonly Button btnDeal = new Button();
    readonly Button btnHit = new Button();
    readonly Button btnStand = new Button();
    readonly Button btnRules = new Button();
    readonly Button btnNew = new Button();
    readonly Button btnMenu = new Button();

    int Goal
    {
        get { return level == Difficulty.Easy ? 150 : 300; }
    }

    int DealerStandOn
    {
        get { return level == Difficulty.Easy ? 16 : 18; }
    }

    public GameForm()
    {
        Text = $"Блэкджек {Version}";
        ClientSize = new Size(600, 545);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        BackColor = Felt;
        ForeColor = TextLight;
        Font = new Font("Segoe UI", 10);
        DoubleBuffered = true;

        BuildMenu();
        BuildGame();
        Controls.Add(pnlGame);
        Controls.Add(pnlMenu);
        ShowMenu();
    }

    void BuildMenu()
    {
        pnlMenu.Dock = DockStyle.Fill;
        pnlMenu.BackColor = Felt;

        Label title = new Label();
        title.Text = "♠ Блэкджек ♥";
        title.Font = new Font("Segoe UI", 30, FontStyle.Bold);
        title.ForeColor = Gold;
        title.TextAlign = ContentAlignment.MiddleCenter;
        title.SetBounds(0, 50, 600, 70);

        Label lblLevel = new Label();
        lblLevel.Text = "Сложность";
        lblLevel.Font = new Font("Segoe UI", 11, FontStyle.Bold);
        lblLevel.SetBounds(130, 150, 340, 26);

        rbEasy.Text = "Лёгкая: цель 150 фишек, дилер берёт до 16";
        rbEasy.Checked = true;
        rbEasy.SetBounds(130, 182, 400, 28);
        rbHard.Text = "Сложная: цель 300 фишек, дилер берёт до 18";
        rbHard.SetBounds(130, 214, 400, 28);

        Button btnPlay = new Button();
        btnPlay.Text = "Играть";
        btnPlay.SetBounds(200, 280, 200, 44);
        StyleButton(btnPlay, Gold, Color.FromArgb(40, 30, 0));

        Button btnRecords = new Button();
        btnRecords.Text = "Рекорды";
        btnRecords.SetBounds(200, 336, 200, 40);
        StyleButton(btnRecords, FeltDark, TextLight);

        Button btnExit = new Button();
        btnExit.Text = "Выход";
        btnExit.SetBounds(200, 388, 200, 40);
        StyleButton(btnExit, FeltDark, TextLight);

        Label version = new Label();
        version.Text = Version;
        version.ForeColor = TextLight;
        version.TextAlign = ContentAlignment.MiddleCenter;
        version.SetBounds(0, 500, 600, 24);

        btnPlay.Click += (s, e) => StartGame();
        btnRecords.Click += (s, e) => ShowRecords();
        btnExit.Click += (s, e) => Close();

        pnlMenu.Controls.AddRange(new Control[]
        {
            title, lblLevel, rbEasy, rbHard, btnPlay, btnRecords, btnExit, version
        });
    }

    void BuildGame()
    {
        pnlGame.Dock = DockStyle.Fill;
        pnlGame.BackColor = Felt;

        Label lblTitle = new Label();
        lblTitle.Text = "♠ Блэкджек ♥";
        lblTitle.Font = new Font("Segoe UI", 22, FontStyle.Bold);
        lblTitle.ForeColor = Gold;
        lblTitle.SetBounds(24, 10, 320, 44);

        lblChips.Font = new Font("Segoe UI", 13, FontStyle.Bold);
        lblChips.ForeColor = Gold;
        lblChips.TextAlign = ContentAlignment.MiddleRight;
        lblChips.SetBounds(340, 18, 236, 30);

        pnlBarBack.BackColor = FeltDark;
        pnlBarBack.SetBounds(24, 58, 552, 8);
        pnlBar.BackColor = Gold;
        pnlBar.Dock = DockStyle.Left;
        pnlBarBack.Controls.Add(pnlBar);

        StyleCaption(lblDealer, 24, 84);
        pnlDealer.SetBounds(24, 108, 552, 104);
        StyleCaption(lblPlayer, 24, 222);
        pnlPlayer.SetBounds(24, 246, 552, 104);

        lblMsg.Font = new Font("Segoe UI", 12, FontStyle.Bold);
        lblMsg.SetBounds(24, 362, 552, 32);

        Label lblBet = new Label();
        lblBet.Text = "Ставка";
        lblBet.Font = new Font("Segoe UI", 11, FontStyle.Bold);
        lblBet.SetBounds(24, 412, 60, 26);

        txtBet.Font = new Font("Segoe UI", 12);
        txtBet.TextAlign = HorizontalAlignment.Center;
        txtBet.SetBounds(90, 408, 70, 30);
        txtBet.Text = "10";

        btnDeal.Text = "Раздать";
        btnDeal.SetBounds(172, 406, 100, 36);
        StyleButton(btnDeal, Gold, Color.FromArgb(40, 30, 0));
        btnHit.Text = "Взять карту";
        btnHit.SetBounds(282, 406, 120, 36);
        StyleButton(btnHit, Color.FromArgb(60, 150, 105), Color.White);
        btnStand.Text = "Хватит";
        btnStand.SetBounds(412, 406, 100, 36);
        StyleButton(btnStand, Color.FromArgb(175, 65, 65), Color.White);

        lblError.ForeColor = LoseColor;
        lblError.SetBounds(24, 450, 552, 24);

        btnRules.Text = "Правила";
        btnRules.SetBounds(24, 490, 100, 34);
        StyleButton(btnRules, FeltDark, TextLight);
        btnNew.Text = "Новая игра";
        btnNew.SetBounds(134, 490, 120, 34);
        StyleButton(btnNew, FeltDark, TextLight);
        btnMenu.Text = "В меню";
        btnMenu.SetBounds(264, 490, 100, 34);
        StyleButton(btnMenu, FeltDark, TextLight);

        btnDeal.Click += (s, e) => ApplyAction(GameAction.Deal);
        btnHit.Click += (s, e) => ApplyAction(GameAction.Hit);
        btnStand.Click += (s, e) => ApplyAction(GameAction.Stand);
        btnRules.Click += (s, e) => ShowRules();
        btnNew.Click += (s, e) => ResetState();
        btnMenu.Click += (s, e) => ShowMenu();

        pnlGame.Controls.AddRange(new Control[]
        {
            lblTitle, lblChips, pnlBarBack, lblDealer, pnlDealer, lblPlayer, pnlPlayer,
            lblMsg, lblBet, txtBet, btnDeal, btnHit, btnStand, lblError, btnRules, btnNew, btnMenu
        });
    }

    static void StyleCaption(Label label, int x, int y)
    {
        label.Font = new Font("Segoe UI", 11, FontStyle.Bold);
        label.ForeColor = TextLight;
        label.SetBounds(x, y, 552, 22);
    }

    static void StyleButton(Button button, Color back, Color fore)
    {
        button.FlatStyle = FlatStyle.Flat;
        button.FlatAppearance.BorderSize = 0;
        button.BackColor = back;
        button.ForeColor = fore;
        button.Font = new Font("Segoe UI", 10, FontStyle.Bold);
        button.Cursor = Cursors.Hand;
    }

    static string LevelName(Difficulty difficulty)
    {
        return difficulty == Difficulty.Easy ? "Лёгкая" : "Сложная";
    }

    void SetMessage(string text, Color color)
    {
        lblMsg.Text = text;
        lblMsg.ForeColor = color;
    }

    void ShowMenu()
    {
        pnlGame.Visible = false;
        pnlMenu.Visible = true;
        Text = $"Блэкджек {Version}";
    }

    void StartGame()
    {
        level = rbHard.Checked ? Difficulty.Hard : Difficulty.Easy;
        dealer = new Dealer(DealerStandOn);
        ResetState();
        pnlMenu.Visible = false;
        pnlGame.Visible = true;
        Text = $"Блэкджек {Version} · {LevelName(level)}";
    }

    void ResetState()
    {
        chips = StartChips;
        bet = 0;
        inRound = false;
        deck = new Deck(rng);
        player.Clear();
        dealer.Clear();
        lblError.Text = "";
        SetMessage("Сделайте ставку и нажмите «Раздать».", TextLight);
        ShowStatus();
    }

    void ShowStatus()
    {
        lblChips.Text = $"Фишки: {chips} / {Goal}";
        int shown = Math.Max(0, Math.Min(chips, Goal));
        pnlBar.Width = (int)(552.0 * shown / Goal);

        pnlDealer.Controls.Clear();
        for (int i = 0; i < dealer.Cards.Count; i++)
            pnlDealer.Controls.Add(new CardControl(dealer.Cards[i], inRound && i > 0));
        pnlPlayer.Controls.Clear();
        foreach (Card card in player.Cards)
            pnlPlayer.Controls.Add(new CardControl(card, false));

        lblDealer.Text = dealer.Cards.Count > 0 && !inRound ? $"Дилер · {dealer.Score}" : "Дилер";
        lblPlayer.Text = player.Cards.Count > 0 ? $"Вы · {player.Score}" : "Вы";

        bool over = IsGameOver();
        txtBet.Enabled = !inRound && !over;
        btnDeal.Enabled = !inRound && !over;
        btnHit.Enabled = inRound;
        btnStand.Enabled = inRound;
    }

    void ApplyAction(GameAction action)
    {
        if (action == GameAction.Deal)
        {
            try
            {
                bet = ReadBet(txtBet.Text, chips);
            }
            catch (InvalidBetException ex)
            {
                lblError.Text = ex.Message;
                return;
            }
            lblError.Text = "";
            player.Clear();
            dealer.Clear();
            player.Add(deck.Draw());
            dealer.Add(deck.Draw());
            player.Add(deck.Draw());
            dealer.Add(deck.Draw());
            inRound = true;
            SetMessage($"Ставка {bet}. Берёте карту или хватит?", TextLight);
            if (player.Score == 21)
                FinishRound();
        }
        else if (action == GameAction.Hit)
        {
            player.Add(deck.Draw());
            if (player.Score > 21)
            {
                chips -= bet;
                inRound = false;
                SetMessage($"Перебор! Вы теряете {bet}.", LoseColor);
            }
            else if (player.Score == 21)
            {
                FinishRound();
            }
        }
        else
        {
            FinishRound();
        }

        ShowStatus();
        if (IsGameOver())
        {
            ShowResult();
            SaveResult(chips >= Goal);
        }
    }

    bool IsGameOver()
    {
        return chips <= 0 || chips >= Goal;
    }

    void ShowResult()
    {
        if (chips >= Goal)
            SetMessage($"ПОБЕДА! У вас {chips} фишек.", Gold);
        else
            SetMessage("ПОРАЖЕНИЕ: фишки закончились.", LoseColor);
    }

    void ShowRules()
    {
        MessageBox.Show(
            $"У вас {StartChips} фишек. Цель: набрать {Goal}. Проигрыш: фишки закончились.\n\n" +
            "Нужно набрать больше очков, чем дилер, но не больше 21.\n" +
            "Карты 2-10 — по номиналу, J/Q/K — 10, туз — 11 или 1.\n" +
            $"Дилер берёт карты, пока у него меньше {DealerStandOn}.\n" +
            "Выигрыш равен ставке, при ничьей ставка возвращается.",
            "Правила");
    }

    void ShowRecords()
    {
        List<RecordEntry> list = RecordsStorage.Load();
        string text = "";
        foreach (RecordEntry entry in list)
            text += $"{LevelName(entry.Level)}: побед {entry.Wins}, поражений {entry.Losses}, лучший результат {entry.BestChips} фишек\n";
        MessageBox.Show(text + "\nФайл: " + RecordsStorage.Location, "Рекорды");
    }

    void SaveResult(bool won)
    {
        try
        {
            List<RecordEntry> list = RecordsStorage.Load();
            RecordEntry entry = list.Find(x => x.Level == level);
            if (won)
            {
                entry.Wins++;
                if (chips > entry.BestChips)
                    entry.BestChips = chips;
            }
            else
            {
                entry.Losses++;
            }
            RecordsStorage.Save(list);
        }
        catch (Exception ex) when (ex is IOException || ex is UnauthorizedAccessException)
        {
            lblError.Text = "Не удалось сохранить рекорд: " + ex.Message;
        }
    }

    void FinishRound()
    {
        while (dealer.CanTakeCard())
            dealer.Add(deck.Draw());
        inRound = false;

        int p = player.Score;
        int d = dealer.Score;
        if (d > 21 || p > d)
        {
            chips += bet;
            SetMessage($"Вы выиграли {bet}.", WinColor);
        }
        else if (p == d)
        {
            SetMessage("Ничья, ставка возвращается.", TextLight);
        }
        else
        {
            chips -= bet;
            SetMessage($"Вы проиграли {bet}.", LoseColor);
        }
    }

    static int ReadBet(string text, int max)
    {
        if (!ReadNumber(text, 1, max, out int value))
            throw new InvalidBetException($"Введите целое число от 1 до {max}.");
        return value;
    }

    static bool ReadNumber(string text, int min, int max, out int value)
    {
        return int.TryParse(text, out value) && value >= min && value <= max;
    }
}
