from . import *

def get_strategy(team: int):
    """
    This function directs the game engine to use the defined strategy.
    It returns a Strategy object containing the functions for initial player formation
    and the logic to be executed each game tick.
    """
    # Both teams will use the same coordinated strategy.
    return Strategy(defensive_formation, coordinated_strategy)

def defensive_formation(score: Score) -> List[Vec2]:
    """
    This function is called at the start of the game, after a goal, or after a
    ball stagnation reset. It defines the initial positions for the four players on our team.
    """
    config = get_config()
    field_width = config.field.width
    field_height = config.field.height
    
    # Player 0: Goalkeeper, positioned centrally in front of our goal.
    # Player 1 & 2: Midfielders, positioned to cover the upper and lower parts of the field.
    # Player 3: Forward, positioned aggressively towards the center.
    return [
        Vec2(field_width * 0.1, field_height * 0.5),    # Goalkeeper
        Vec2(field_width * 0.35, field_height * 0.3),   # Top Midfielder
        Vec2(field_width * 0.35, field_height * 0.7),   # Bottom Midfielder
        Vec2(field_width * 0.45, field_height * 0.5),   # Forward
    ]

def coordinated_strategy(game: GameState) -> List[PlayerAction]:
    """
    This function is called every game tick and determines the actions for each of the 4 players.
    It implements a role-based strategy:
    - Player 0 is a dedicated Goalkeeper.
    - The player with the ball becomes the Attacker.
    - Other players act as Support, positioning themselves for passes or to intercept the ball.
    """
    actions = []
    config = get_config()
    my_team = game.team(Team.Self)

    for i in range(NUM_PLAYERS):
        player = my_team[i]
        
        # Role-based action assignment
        if i == 0:
            # Player 0 is the Goalkeeper
            action = goalkeeper_action(player, game, config)
        elif game.ball_owner == player.id:
            # This player has the ball and will act as the Attacker
            action = attacker_action(player, game, config)
        else:
            # This player is a Support player
            action = support_action(player, game, config)
            
        actions.append(action)
    
    return actions

def goalkeeper_action(player, game, config) -> PlayerAction:
    """
    Defines the behavior for the goalkeeper.
    If the goalie has the ball, it passes to the most forward teammate.
    Otherwise, it positions itself between the ball and the goal, staying out of
    the goal's bounding box.
    """
    # --- Offensive Action: Passing ---
    if game.ball_owner == player.id:
        my_team = game.team(Team.Self)
        best_pass_target = None
        max_x_position = -1

        # Find the most forward teammate to pass to
        for teammate in my_team:
            if teammate.id == player.id:
                continue
            if teammate.pos.x > max_x_position:
                max_x_position = teammate.pos.x
                best_pass_target = teammate.pos

        if best_pass_target:
            return PlayerAction(Vec2(0, 0), best_pass_target)
        else:
            # Fallback: No teammates, kick towards enemy goal
            enemy_goal = config.field.goal_other()
            return PlayerAction(enemy_goal - player.pos, enemy_goal)

    # --- Defensive Action: Goal Protection ---
    else:
        my_goal_center = config.field.goal_self()
        ball_pos = game.ball.pos
        player_radius = config.player.radius

        # Since 'goal_box_self' does not exist, we must define the goal
        # boundaries manually. We'll estimate the goal's height as a
        # fraction of the field's height. A value of 30% is a reasonable guess.
        goal_height = config.field.height * 0.3
        goal_half_height = goal_height / 2

        goal_post_min_y = my_goal_center.y - goal_half_height
        goal_post_max_y = my_goal_center.y + goal_half_height
        
        # The goal line is at x=0 for the left team.
        goal_line_x = my_goal_center.x

        # 1. Set the goalie's defensive line slightly in front of the goal.
        #    This ensures the goalie stays on the field and doesn't enter the goal.
        defense_x = goal_line_x + player_radius

        # 2. Calculate the ideal Y position to block the ball.
        #    This is the point on the defensive line that is collinear with
        #    the ball and the center of our goal.
        goal_to_ball_vec = ball_pos - my_goal_center

        if abs(goal_to_ball_vec.x) < 1e-6:
            target_y = ball_pos.y
        else:
            slope = goal_to_ball_vec.y / goal_to_ball_vec.x
            target_y = my_goal_center.y + slope * (defense_x - my_goal_center.x)

        # 3. Clamp the Y position to keep the goalie between the goalposts.
        #    A buffer is used so the goalie doesn't get stuck on the posts.
        min_y_clamp = goal_post_min_y + player_radius
        max_y_clamp = goal_post_max_y - player_radius
        final_y = max(min_y_clamp, min(target_y, max_y_clamp))

        # 4. Assemble the final target position.
        final_pos = Vec2(defense_x, final_y)
        
        # 5. Move towards the calculated defensive position.
        move_direction = final_pos - player.pos
        
        return PlayerAction(move_direction, None)


def attacker_action(player, game, config) -> PlayerAction:
    """
    Defines the behavior for the player with the ball (non-goalie).
    The attacker moves towards the enemy goal and shoots.
    """
    enemy_goal = config.field.goal_other()
    move_direction = enemy_goal - player.pos
    pass_target = enemy_goal
    
    return PlayerAction(move_direction, pass_target)

def support_action(player, game, config) -> PlayerAction:
    """
    Defines the behavior for players without the ball (excluding the goalkeeper).
    If the ball is free, the closest support player will chase it.
    Otherwise, they will position themselves offensively or defensively.
    """
    if game.is_ball_free:
        support_players = [p for p in game.team(Team.Self) if p.id != 0]
        if not support_players:
            return PlayerAction(Vec2(0, 0), None)
        closest_player = min(support_players, key=lambda p: p.pos.dist(game.ball.pos))
        if player.id == closest_player.id:
            return PlayerAction(game.ball.pos - player.pos, None)

    my_team_ids = [p.id for p in game.team(Team.Self)]
    my_team_has_ball = game.ball_owner in my_team_ids

    if my_team_has_ball:
        ball_carrier = game.players[game.ball_owner]
        vertical_offset = 80 if player.id == 2 else -80
        support_position = ball_carrier.pos + Vec2(60, vertical_offset)
    else:
        my_goal = config.field.goal_self()
        ball_to_goal_vec = my_goal - game.ball.pos
        defensive_position = game.ball.pos + ball_to_goal_vec.normalize() * 120
        defensive_position.x = max(defensive_position.x, config.field.width * 0.25)
        support_position = defensive_position

    move_direction = support_position - player.pos
    return PlayerAction(move_direction, None)